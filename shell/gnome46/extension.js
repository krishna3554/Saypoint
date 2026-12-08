import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import St from 'gi://St';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as PanelMenu from 'resource:///org/gnome/shell/ui/panelMenu.js';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';

const XML = `<node><interface name="org.saypoint.Overlay1">
  <property name="Version" type="u" access="read"/>
  <method name="ShowTestRing">
    <arg type="u" direction="in" name="monitor"/>
    <arg type="d" direction="in" name="x"/>
    <arg type="d" direction="in" name="y"/>
    <arg type="d" direction="in" name="width"/>
    <arg type="d" direction="in" name="height"/>
  </method>
  <method name="Clear"/>
</interface></node>`;

export default class SaypointOverlay extends Extension {
    get Version() { return 1; }

    enable() {
        this._ring = null;
        this._timeout = 0;
        this._dbus = Gio.DBusExportedObject.wrapJSObject(XML, this);
        this._dbus.export(Gio.DBus.session, '/org/saypoint/Overlay');
        this._name = Gio.bus_own_name_on_connection(
            Gio.DBus.session, 'org.saypoint.Overlay', Gio.BusNameOwnerFlags.NONE, null, null);
        this._monitors = Main.layoutManager.connect('monitors-changed', () => this.Clear());
        this._lock = Main.sessionMode.connect('updated', () => this.Clear());
        this._settings = this.getSettings();
        this._panel = new PanelMenu.Button(0.0, 'Saypoint');
        this._panel.add_child(new St.Label({text: 'Saypoint', y_align: Clutter.ActorAlign.CENTER}));
        this._panel.menu.addAction('Quick ask', () => this._activate('QuickAsk', '--popup'));
        this._panel.menu.addAction('Open full app', () => this._activate('OpenApp', '--app'));
        this._panel.menu.addAction('Stop', () => {
            this.Clear();
            Gio.DBus.session.call('org.saypoint.App', '/org/saypoint/App', 'org.saypoint.App1',
                'Stop', null, null, Gio.DBusCallFlags.NONE, 1000, null, null);
        });
        Main.panel.addToStatusArea(this.uuid, this._panel);
        this._windows = new Map();
        this._pendingWindows = new Set();
        this._created = global.display.connect('window-created', (_display, window) => {
            const id = GLib.idle_add(GLib.PRIORITY_DEFAULT_IDLE, () => {
                this._pendingWindows.delete(id);
                // Only track our application; no other window titles or pixels are inspected.
                if (['Saypoint', 'saypoint', 'org.saypoint.App'].includes(window.get_wm_class()))
                    this._watch(window);
                return GLib.SOURCE_REMOVE;
            });
            this._pendingWindows.add(id);
        });
        for (const actor of global.get_window_actors()) {
            const window = actor.meta_window;
            if (['Saypoint', 'saypoint', 'org.saypoint.App'].includes(window.get_wm_class()))
                this._watch(window);
        }
    }

    _activate(method, mode) {
        Gio.DBus.session.call('org.saypoint.App', '/org/saypoint/App', 'org.saypoint.App1',
            method, null, null, Gio.DBusCallFlags.NONE, 1000, null, (connection, result) => {
                try {
                    connection.call_finish(result);
                } catch (error) {
                    if (Gio.DBusError.is_remote_error(error) &&
                        ['org.freedesktop.DBus.Error.ServiceUnknown',
                         'org.freedesktop.DBus.Error.NameHasNoOwner'].includes(
                            Gio.DBusError.get_remote_error(error))) {
                        try {
                            Gio.Subprocess.new([this._settings.get_string('executable'), mode],
                                Gio.SubprocessFlags.NONE);
                        } catch (_launchError) {
                            Main.notify('Saypoint', 'Set the installed launcher path in extension settings.');
                        }
                    } else {
                        Main.notify('Saypoint', 'The app could not respond. Try opening it from Applications.');
                    }
                }
            });
    }

    _watch(window) {
        if (this._windows.has(window))
            return;
        const place = () => {
            if (window.get_title() !== 'Saypoint · Quick ask' || window.is_fullscreen())
                return;
            const monitor = Main.layoutManager.currentMonitor;
            if (!monitor)
                return;
            const area = Main.layoutManager.getWorkAreaForMonitor(monitor.index);
            const rect = window.get_frame_rect();
            window.move_frame(false, area.x + Math.max(0, Math.floor((area.width - rect.width) / 2)),
                area.y + 12);
        };
        const ids = [window.connect('notify::title', place), window.connect('size-changed', place)];
        ids.push(window.connect('unmanaged', () => {
            for (const id of ids)
                window.disconnect(id);
            this._windows.delete(window);
        }));
        this._windows.set(window, ids);
        place();
    }

    ShowTestRing(monitor, x, y, width, height) {
        this.Clear();
        if (Main.sessionMode.isLocked || Main.sessionMode.isGreeter)
            return;
        const m = Main.layoutManager.monitors[monitor];
        if (!m || ![x, y, width, height].every(Number.isFinite) ||
            x < 0 || y < 0 || width <= 0 || height <= 0 || x + width > 1 || y + height > 1)
            throw new Error('Invalid monitor or normalized test coordinates');
        this._ring = new St.Widget({
            style_class: 'saypoint-ring', reactive: false, can_focus: false,
            x: m.x + x * m.width, y: m.y + y * m.height,
            width: width * m.width, height: height * m.height,
        });
        Main.layoutManager.addChrome(this._ring, {affectsInputRegion: false});
        this._timeout = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 15000, () => {
            this._timeout = 0;
            this.Clear();
            return GLib.SOURCE_REMOVE;
        });
    }

    Clear() {
        if (this._timeout) {
            GLib.source_remove(this._timeout);
            this._timeout = 0;
        }
        if (this._ring) {
            Main.layoutManager.removeChrome(this._ring);
            this._ring.destroy();
            this._ring = null;
        }
    }

    disable() {
        this.Clear();
        global.display.disconnect(this._created);
        for (const id of this._pendingWindows)
            GLib.source_remove(id);
        this._pendingWindows.clear();
        for (const [window, ids] of this._windows) {
            for (const id of ids)
                window.disconnect(id);
        }
        this._windows.clear();
        this._panel.destroy();
        this._settings = null;
        Main.layoutManager.disconnect(this._monitors);
        Main.sessionMode.disconnect(this._lock);
        this._dbus.unexport();
        this._dbus = null;
        Gio.bus_unown_name(this._name);
    }
}
