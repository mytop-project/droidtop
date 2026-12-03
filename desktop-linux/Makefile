PREFIX ?= /usr
BINDIR ?= $(PREFIX)/bin
DATADIR ?= $(PREFIX)/share
SESSIONDIR ?= $(DATADIR)/wayland-sessions
APPDIR ?= $(DATADIR)/applications
PORTALDIR ?= $(DATADIR)/xdg-desktop-portal
# Lavender's own Plasma files and session settings. Stock Plasma owns nothing here.
LAVENDER_PREFIX ?= /usr/lib/lavender

.PHONY: install
install:
	@case "$(LAVENDER_PREFIX)" in /*) ;; *) echo 'LAVENDER_PREFIX must be absolute for the Lavender session.' >&2; exit 1;; esac
	@case "$(BINDIR)" in /*) ;; *) echo 'BINDIR must be absolute for desktop launchers.' >&2; exit 1;; esac
	@case "$(DATADIR)" in /*) ;; *) echo 'DATADIR must be absolute for session assets.' >&2; exit 1;; esac
	@case "$(SESSIONDIR)" in /*) ;; *) echo 'SESSIONDIR must be absolute for display manager entries.' >&2; exit 1;; esac
	@case "$(APPDIR)" in /*) ;; *) echo 'APPDIR must be absolute for application menu entries.' >&2; exit 1;; esac
	@case "$(PORTALDIR)" in /*) ;; *) echo 'PORTALDIR must be absolute for desktop portal settings.' >&2; exit 1;; esac
	install -d "$(DESTDIR)$(BINDIR)" "$(DESTDIR)$(DATADIR)/mytop-session" "$(DESTDIR)$(SESSIONDIR)" "$(DESTDIR)$(PORTALDIR)"
	install -m 644 mytop-portals.conf mytop-lxqt-portals.conf "$(DESTDIR)$(PORTALDIR)/"
	install -D -m 644 mytop-lavender-portals.conf "$(DESTDIR)$(LAVENDER_PREFIX)/share/xdg-desktop-portal/mytop-lavender-portals.conf"
	install -d "$(DESTDIR)$(DATADIR)/mytop-session/lxqt-managed-panel/autostart"
	install -m 644 lxqt-managed-panel/autostart/*.desktop "$(DESTDIR)$(DATADIR)/mytop-session/lxqt-managed-panel/autostart/"
	asset_path=$$(printf '%s' "$(DATADIR)/mytop-session" | sed 's/[&|]/\\&/g'); \
		sed "s|@MYTOP_SESSION_DATADIR@|$$asset_path|g" mytop-session > "$(DESTDIR)$(BINDIR)/mytop-session"
	chmod 755 "$(DESTDIR)$(BINDIR)/mytop-session"
	lavender_path=$$(printf '%s' "$(LAVENDER_PREFIX)" | sed 's/[&|]/\\&/g'); \
		sed "s|@LAVENDER_PREFIX@|$$lavender_path|g" mytop-lavender-env > "$(DESTDIR)$(DATADIR)/mytop-session/mytop-lavender-env"
	chmod 644 "$(DESTDIR)$(DATADIR)/mytop-session/mytop-lavender-env"
	install -m 755 mytop-windowcast mytop-lavender-shell mytop-lavender-launcher mytop-lavender-lock mytop-lavender-autostart "$(DESTDIR)$(DATADIR)/mytop-session/"
	install -D -m 644 lavender-share/dbus-1/services/org.kde.KSplash.service "$(DESTDIR)$(LAVENDER_PREFIX)/share/dbus-1/services/org.kde.KSplash.service"
	install -D -m 644 lavender-config/plasma-welcomerc "$(DESTDIR)$(LAVENDER_PREFIX)/etc/xdg/plasma-welcomerc"
	install -d "$(DESTDIR)$(APPDIR)"
	install -m 755 mytop-containers "$(DESTDIR)$(BINDIR)/mytop-containers"
	container_path=$$(printf '%s' "$(BINDIR)/mytop-containers" | sed 's/[&|]/\\&/g'); \
		sed "s|@MYTOP_CONTAINERS_EXEC@|$$container_path|g" mytop-containers.desktop > "$(DESTDIR)$(APPDIR)/mytop-containers.desktop"
	chmod 644 "$(DESTDIR)$(APPDIR)/mytop-containers.desktop"
	set -e; session_path=$$(printf '%s' "$(BINDIR)/mytop-session" | sed 's/[&|]/\\&/g'); \
	lavender_path=$$(printf '%s' "$(LAVENDER_PREFIX)" | sed 's/[&|]/\\&/g'); \
	for session in mytop mytop-lxqt mytop-native mytop-native-lxqt mytop-native-lavender; do \
		sed -e "s|@MYTOP_SESSION_EXEC@|$$session_path|g" -e "s|@LAVENDER_PREFIX@|$$lavender_path|g" "$$session.desktop" > "$(DESTDIR)$(SESSIONDIR)/$$session.desktop"; \
		chmod 644 "$(DESTDIR)$(SESSIONDIR)/$$session.desktop"; \
	done
	install -D -m 644 mytop-preview.svg "$(DESTDIR)$(DATADIR)/icons/hicolor/scalable/apps/mytop-preview.svg"
	install -m 644 lavender-wallpaper.svg "$(DESTDIR)$(DATADIR)/mytop-session/"
	install -m 644 sway.conf waybar.json native-waybar.json style.css "$(DESTDIR)$(DATADIR)/mytop-session/"
