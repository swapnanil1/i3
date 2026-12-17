// Three independent StatusNotifier clients. Verify actual pixels on the Xvfb bar.
#include <X11/Xutil.h>
#include <gio/gio.h>
#include <stdlib.h>
#include <string.h>

static const unsigned long colors[] = {0xea315b, 0x38db72, 0x5172fc};
static const char xml[] =
    "<node><interface name='org.kde.StatusNotifierItem'>"
    "<property name='Category' type='s' access='read'/>"
    "<property name='IconPixmap' type='a(iiay)' access='read'/>"
    "<property name='Id' type='s' access='read'/>"
    "<property name='Title' type='s' access='read'/>"
    "<property name='Status' type='s' access='read'/>"
    "</interface></node>";

static GVariant *property(GDBusConnection *bus, const char *sender, const char *path,
                          const char *iface, const char *key, GError **error, gpointer id) {
    if (!strcmp(key, "Category")) return g_variant_new_string("ApplicationStatus");
    if (!strcmp(key, "Status")) return g_variant_new_string("Active");
    if (strcmp(key, "IconPixmap")) return g_variant_new_string(id);
    guint32 pixels[26 * 26];
    guint32 argb = GUINT32_TO_BE(0xff000000 | colors[atoi(id)]);
    for (size_t i = 0; i < G_N_ELEMENTS(pixels); i++) pixels[i] = argb;
    GVariantBuilder icons;
    g_variant_builder_init(&icons, G_VARIANT_TYPE("a(iiay)"));
    g_variant_builder_add(&icons, "(ii@ay)", 26, 26,
        g_variant_new_fixed_array(G_VARIANT_TYPE_BYTE, pixels, sizeof pixels, 1));
    return g_variant_builder_end(&icons);
}

static int check_bar(gboolean without_green) {
    Display *d = XOpenDisplay(NULL);
    if (!d) return 1;
    XImage *image = XGetImage(d, DefaultRootWindow(d), DisplayWidth(d, 0) - 180, 0,
                              180, 38, AllPlanes, ZPixmap);
    if (!image) {
        XCloseDisplay(d);
        return 1;
    }
    int counts[G_N_ELEMENTS(colors)] = {0};
    for (int y = 0; y < image->height; y++)
        for (int x = 0; x < image->width; x++)
            for (size_t i = 0; i < G_N_ELEMENTS(colors); i++)
                if (XGetPixel(image, x, y) == colors[i]) counts[i]++;
    XDestroyImage(image);
    XCloseDisplay(d);
    for (size_t i = 0; i < G_N_ELEMENTS(colors); i++)
        if (without_green && i == 1 ? counts[i] != 0 : counts[i] < 100) return 1;
    return 0;
}

int main(int argc, char **argv) {
    if (argc == 1) return check_bar(FALSE);
    if (argc == 2 && !strcmp(argv[1], "--without-green")) return check_bar(TRUE);
    if (argc != 2 || strlen(argv[1]) != 1 || !strchr("012", argv[1][0])) return 1;
    static const GDBusInterfaceVTable ops = {.get_property = property};
    GDBusConnection *bus = g_bus_get_sync(G_BUS_TYPE_SESSION, NULL, NULL);
    GDBusNodeInfo *node = g_dbus_node_info_new_for_xml(xml, NULL);
    if (!bus || !node || !g_dbus_connection_register_object(bus, "/StatusNotifierItem",
        node->interfaces[0], &ops, argv[1], NULL, NULL)) return 1;
    g_dbus_connection_call(bus, "org.kde.StatusNotifierWatcher", "/StatusNotifierWatcher",
        "org.kde.StatusNotifierWatcher", "RegisterStatusNotifierItem",
        g_variant_new("(s)", "/StatusNotifierItem"), NULL, G_DBUS_CALL_FLAGS_NONE,
        3000, NULL, NULL, NULL);
    g_main_loop_run(g_main_loop_new(NULL, FALSE));
    return 0;
}
