import St from 'gi://St';
import Clutter from 'gi://Clutter';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as PanelMenu from 'resource:///org/gnome/shell/ui/panelMenu.js';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';

export default class LavenderApps extends Extension {
    enable() {
        this.button = new PanelMenu.Button(
            0.0, 'Applications', true
        );

        this.button.add_child(new St.Icon({
            icon_name: 'view-grid-symbolic',
            style_class: 'system-status-icon'
        }));

        this.button.connect('button-press-event', () => {
            Main.overview.showApps();
            return Clutter.EVENT_STOP;
        });

        Main.panel.addToStatusArea(
            this.uuid, this.button, 0, 'left'
        );
    }

    disable() {
        this.button?.destroy();
        this.button = null;
    }
}
