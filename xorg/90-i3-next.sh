#!/bin/sh
# Ly sources executable xinitrc.d scripts before exec'ing the window manager.
# Only touch X11 sessions for users who installed this profile.
if [ -n "${DISPLAY:-}" ] && [ "${XDG_SESSION_TYPE:-x11}" = x11 ] &&
   [ -f "${HOME}/.config/i3-next/i3/config" ]; then
    case ${XDG_SESSION_DESKTOP:-${XDG_CURRENT_DESKTOP:-${DESKTOP_SESSION:-}}} in
        i3|i3-with-shmlog)
            export XDG_CURRENT_DESKTOP=i3 XDG_SESSION_DESKTOP=i3
            export DESKTOP_SESSION=i3 XDG_SESSION_TYPE=x11
            unset WAYLAND_DISPLAY SWAYSOCK
            # Drop Wayland-only overrides. Leave toolkit fallback lists intact.
            if [ "${GDK_BACKEND:-}" = wayland ]; then unset GDK_BACKEND; fi
            case ${QT_QPA_PLATFORM:-} in wayland|wayland-egl) unset QT_QPA_PLATFORM ;; esac
            if [ "${SDL_VIDEODRIVER:-}" = wayland ]; then unset SDL_VIDEODRIVER; fi
            if [ "${SDL_VIDEO_DRIVER:-}" = wayland ]; then unset SDL_VIDEO_DRIVER; fi
            ;;
    esac
fi
