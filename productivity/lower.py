# i3 doesn't honor GTK's keep-below hint for unmanaged windows.
import ctypes as c
import time
x = c.CDLL("libX11.so.6")
x.XOpenDisplay.restype = c.c_void_p
d = c.c_void_p(x.XOpenDisplay(None))
if not d:
    raise SystemExit("No display")
root = x.XDefaultRootWindow(d)
for attempt in range(30):
    parent, base, count = c.c_ulong(), c.c_ulong(), c.c_uint()
    children = c.POINTER(c.c_ulong)()
    x.XQueryTree(d, root, c.byref(base), c.byref(parent), c.byref(children), c.byref(count))
    for win in children[:count.value]:
        title = c.c_char_p()
        if x.XFetchName(d, win, c.byref(title)):
            match = title.value == b"Eww - i3-productivity"
            x.XFree(title)
            if match:
                x.XLowerWindow(d, win)
                x.XSync(d, 0)
                raise SystemExit(0)
    x.XFree(children)
    time.sleep(.05)
raise SystemExit("Could not find the Eww desktop window")
