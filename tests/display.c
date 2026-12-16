// Run only on the private TrueColor Xvfb display created by tests/x11.
#include <SDL3/SDL.h>
#include <X11/Xutil.h>
#include <stdio.h>
#include <stdlib.h>

static SDL_Window *game;

static void require(bool ok, const char *step) {
    if (!ok) {
        fprintf(stderr, "Display test failed at %s (%s)\n", step, SDL_GetError());
        exit(1);
    }
}

static unsigned long sample(Display *d, Window w, int x, int y) {
    XImage *image = XGetImage(d, w, x, y, 1, 1, AllPlanes, ZPixmap);
    require(image != NULL, "XGetImage");
    unsigned long pixel = XGetPixel(image, 0, 0);
    XDestroyImage(image);
    return pixel;
}

enum Mode { TILED, FLOATING, FULLSCREEN };

static void frames(const char *step, enum Mode mode) {
    SDL_PropertiesID props = SDL_GetWindowProperties(game);
    Display *d = SDL_GetPointerProperty(props, SDL_PROP_WINDOW_X11_DISPLAY_POINTER, NULL);
    Window w = SDL_GetNumberProperty(props, SDL_PROP_WINDOW_X11_WINDOW_NUMBER, 0);
    require(d && w, "SDL X11 window");
    Window root = DefaultRootWindow(d), child;
    XWindowAttributes a;
    int x, y;
    for (int attempt = 0; ; attempt++) {
        require(attempt < 100, step);
        SDL_Delay(10);
        SDL_PumpEvents();
        require(XGetWindowAttributes(d, w, &a), "window geometry");
        if (a.map_state != IsViewable || SDL_GetKeyboardFocus() != game) continue;
        XTranslateCoordinates(d, w, root, 0, 0, &x, &y, &child);
        int width = DisplayWidth(d, 0), height = DisplayHeight(d, 0);
        if (mode == FULLSCREEN && x == 0 && y == 0 && a.width == width && a.height == height) break;
        if (mode == TILED && a.width > width / 2 && a.height < height) break;
        if (mode == FLOATING && a.width <= 800 && a.height <= 450) break;
    }
    SDL_Surface *s = SDL_GetWindowSurface(game);
    require(s && s->w == a.width && s->h == a.height, "drawable size");
    for (int i = 0; i < 2; i++) {
        Uint8 r = i ? 216 : 24, b = i ? 80 : 192;
        require(SDL_FillSurfaceRect(s, NULL, SDL_MapSurfaceRGB(s, r, 64, b)), "fill");
        require(SDL_UpdateWindowSurface(game), "present");
        XSync(d, False);
        unsigned long color = (r << 16) | (64 << 8) | b;
        require(sample(d, w, 40, 40) == color, "window capture");
        require(sample(d, root, x + 40, y + 40) == color, "desktop capture");
    }
    printf("%s %dx%d passed\n", step, a.width, a.height);
}

int main(void) {
    require(SDL_Init(SDL_INIT_VIDEO), "video");
    game = SDL_CreateWindow("i3 SDL test", 800, 450, SDL_WINDOW_RESIZABLE);
    require(game != NULL, "create");
    frames("Tiled", TILED);
    require(system("i3-msg -q 'floating enable, resize set 800 450, move position center'") == 0, "float");
    frames("Floating", FLOATING);
    for (int cycle = 0; cycle < 3; cycle++) {
        require(SDL_SetWindowFullscreen(game, true) && SDL_SyncWindow(game), "enter fullscreen");
        frames("Fullscreen", FULLSCREEN);
        require(system("i3-msg -q 'workspace number 9'") == 0, "switch away");
        SDL_Delay(100);
        SDL_PumpEvents();
        require(SDL_GetKeyboardFocus() != game, "focus lost");
        require(system("i3-msg -q 'workspace number 1'") == 0, "return");
        frames("Fullscreen after workspace switch", FULLSCREEN);
        require(SDL_SetWindowFullscreen(game, false) && SDL_SyncWindow(game), "leave fullscreen");
        frames("Windowed", FLOATING);
    }
    require(SDL_SetWindowBordered(game, false) && SDL_SyncWindow(game), "remove borders");
    frames("Borderless window", FLOATING);
    SDL_DestroyWindow(game);
    SDL_Quit();
    return 0;
}
