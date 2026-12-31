#!/usr/bin/env python3
"""Lavender Calculator — a native, system-aware GTK 4 calculator."""
import gi
gi.require_version("Gtk","4.0")
gi.require_version("Adw","1")
from gi.repository import Gtk, Adw, Gdk, Pango
from decimal import Decimal
from pathlib import Path
import sys
from engine import calculate, display, CalcError

HERE=Path(__file__).resolve().parent

def label(text="", cls=None, align=0):
    w=Gtk.Label(label=text,xalign=align)
    if cls: w.add_css_class(cls)
    return w

class Calculator(Adw.Application):
    def __init__(self):
        super().__init__(application_id="io.github.lavender.Calculator")
        self.win=None
        self.ans=Decimal(0)
        self.memory=Decimal(0)
        self.degrees=True
        self.completed=False
        self.editing=False
        self.history=[]
        self.history_page=0
        self.page_size=4
        self.result_value=None

    def do_activate(self):
        if self.win:
            self.win.present()
            return
        self.manager=Adw.StyleManager.get_default()
        self.manager.set_color_scheme(Adw.ColorScheme.PREFER_LIGHT)
        self.win=Adw.ApplicationWindow(application=self,title="Lavender Calculator")
        self.win.set_default_size(400,540)
        self.win.set_size_request(315,-1)
        self.win.add_css_class("lavender-calc")
        css=Gtk.CssProvider()
        css.load_from_path(str(HERE/"style.css"))
        Gtk.StyleContext.add_provider_for_display(
            self.win.get_display(),css,Gtk.STYLE_PROVIDER_PRIORITY_USER+1)
        self.win.set_content(self.build())
        self.manager.connect("notify::dark",self.theme_changed)
        self.theme_changed()
        self.win.present()
        self.entry.grab_focus()

    def theme_changed(self,*_):
        dark=self.manager.get_dark()
        self.win.remove_css_class("day" if dark else "night")
        self.win.add_css_class("night" if dark else "day")

    def build(self):
        root=Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        header=Adw.HeaderBar()
        header.set_title_widget(Gtk.Label(label="Lavender Calculator"))
        self.history_menu=Gtk.MenuButton(icon_name="document-open-recent-symbolic")
        self.history_menu.set_tooltip_text("Calculation history")
        header.pack_start(self.history_menu)
        menu=Gtk.MenuButton(icon_name="open-menu-symbolic")
        menu.set_tooltip_text("Appearance")
        popover=Gtk.Popover()
        choices=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=5)
        for side in ("top","bottom","start","end"): getattr(choices,"set_margin_"+side)(10)
        choices.append(label("Appearance","heading"))
        group=None
        for title,scheme in [("Follow system",Adw.ColorScheme.PREFER_LIGHT),
                             ("Pearl Light",Adw.ColorScheme.FORCE_LIGHT),
                             ("Midnight Dark",Adw.ColorScheme.FORCE_DARK)]:
            choice=Gtk.CheckButton(label=title)
            if group is None:
                group=choice
                choice.set_active(True)
            else: choice.set_group(group)
            choice.connect("toggled",lambda btn,s=scheme: self.manager.set_color_scheme(s) if btn.get_active() else None)
            choices.append(choice)
        popover.set_child(choices); menu.set_popover(popover); header.pack_end(menu)
        root.append(header)

        # All main controls are native, non-scrolling children of this box.
        # GTK derives the minimum window size from their own measurements.
        body=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=8)
        body.set_vexpand(True)
        for side in ("top","bottom","start","end"): getattr(body,"set_margin_"+side)(10)
        root.append(body)

        modes=Gtk.Box(spacing=6,homogeneous=True)
        self.basic=Gtk.ToggleButton(label="Basic")
        self.scientific=Gtk.ToggleButton(label="Scientific")
        self.scientific.set_group(self.basic); self.basic.set_active(True)
        for btn in (self.basic,self.scientific):
            btn.add_css_class("mode"); modes.append(btn)
        body.append(modes)

        card=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=6)
        card.add_css_class("readout")
        top=Gtk.Box(spacing=6)
        self.memory_label=label("MEMORY","quiet")
        self.memory_label.set_visible(False)
        self.status=label("Ready","quiet")
        self.status.set_hexpand(True)
        self.status.set_ellipsize(Pango.EllipsizeMode.END)
        self.status.set_single_line_mode(True)
        top.append(self.status); top.append(self.memory_label)
        card.append(top)
        self.entry=Gtk.Entry()
        self.entry.set_alignment(1)
        self.entry.set_width_chars(12)
        self.entry.set_placeholder_text("0")
        self.entry.set_max_length(256)
        self.entry.add_css_class("expression")
        self.entry.set_tooltip_text("Type an expression; press Enter to calculate")
        self.entry.connect("activate",lambda *_:self.equals())
        self.entry.connect("changed",self.changed)
        controller=Gtk.EventControllerKey()
        controller.connect("key-pressed",self.key_pressed)
        self.entry.add_controller(controller)
        card.append(self.entry)
        result_row=Gtk.Box(spacing=8)
        self.result=label("0","result",1)
        self.result.set_ellipsize(Pango.EllipsizeMode.START)
        self.result.set_hexpand(True)
        self.result.set_selectable(True)
        result_row.append(self.result)
        copy=Gtk.Button(icon_name="edit-copy-symbolic")
        copy.set_tooltip_text("Copy result")
        copy.set_valign(Gtk.Align.CENTER)
        copy.connect("clicked",lambda *_:self.copy())
        result_row.append(copy); card.append(result_row)
        body.append(card)

        # History uses a paginated popover, never displacing the keypad.
        self.history_popup=Gtk.Popover()
        hist=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=5)
        hist.add_css_class("history-box")
        hist.set_size_request(250,-1)
        title_row=Gtk.Box(spacing=6)
        title=label("History","heading"); title.set_hexpand(True); title_row.append(title)
        clear=Gtk.Button(label="Clear")
        clear.add_css_class("mini"); clear.connect("clicked",lambda *_:self.clear_history())
        title_row.append(clear); hist.append(title_row)
        self.hist_rows=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=3)
        hist.append(self.hist_rows)
        nav=Gtk.Box(spacing=5)
        self.hist_prev=Gtk.Button(icon_name="go-previous-symbolic")
        self.hist_prev.add_css_class("mini")
        self.hist_prev.set_tooltip_text("Newer calculations")
        self.hist_prev.connect("clicked",lambda *_:self.history_step(-1))
        self.hist_page_label=label("1 / 1","quiet",.5); self.hist_page_label.set_hexpand(True)
        self.hist_next=Gtk.Button(icon_name="go-next-symbolic")
        self.hist_next.add_css_class("mini")
        self.hist_next.set_tooltip_text("Older calculations")
        self.hist_next.connect("clicked",lambda *_:self.history_step(1))
        nav.append(self.hist_prev); nav.append(self.hist_page_label); nav.append(self.hist_next)
        hist.append(nav); self.history_popup.set_child(hist)
        self.history_menu.set_popover(self.history_popup)
        self.refresh_history()

        # Scientific mode reveals a second column instead of adding rows.
        # Hidden children take no space in Basic mode.
        controls=Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL,spacing=12,homogeneous=True)
        controls.set_vexpand(True)
        body.append(controls)
        self.science_panel=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=6)
        self.science_panel.set_vexpand(True)
        self.science_panel.set_hexpand(True)
        self.science_panel.set_visible(False)
        scitop=Gtk.Box(spacing=6)
        s=label("Functions","heading"); s.set_hexpand(True); scitop.append(s)
        self.angle=Gtk.ToggleButton(label="DEG")
        self.angle.add_css_class("mini")
        self.angle.set_tooltip_text("Switch degrees / radians")
        self.angle.connect("toggled",self.angle_changed)
        scitop.append(self.angle); self.science_panel.append(scitop)
        self.science_panel.append(self.grid([
            ("sin","sin("),("cos","cos("),("tan","tan("),("π","pi"),
            ("asin","asin("),("acos","acos("),("atan","atan("),("e","e"),
            ("√","sqrt("),("x²","^2"),("xʸ","^"),("x!","!"),
            ("log","log("),("ln","ln("),("exp","exp("),("|x|","abs(")],
            mini=True,expand=True))
        controls.append(self.science_panel)

        pad=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=5)
        pad.set_hexpand(True); pad.set_vexpand(True)
        pad.append(self.grid([("MC","mc"),("MR","mr"),("M+","mplus"),("M−","mminus")],mini=True))
        pad.append(self.grid([("(","("),(")",")"),("Ans","ans"),("⌫","back")],mini=True))
        pad.append(self.grid([
            ("AC","clear"),("±","sign"),("%","%"),("÷","÷"),
            ("7","7"),("8","8"),("9","9"),("×","×"),
            ("4","4"),("5","5"),("6","6"),("−","−"),
            ("1","1"),("2","2"),("3","3"),("+","+"),
            (".","."),("0","0"),("^","^"),("=","equals")],expand=True))
        controls.append(pad)
        self.scientific.connect("toggled",self.mode_changed)
        return root

    def mode_changed(self,button):
        scientific=button.get_active()
        self.science_panel.set_visible(scientific)
        # Preserve the height; GTK enforces its measured content minimum.
        # Expand horizontally for the second column and return to a compact
        # window when Basic is selected, unless the user maximized it.
        if not self.win.is_maximized() and not self.win.is_fullscreen():
            _,height=self.win.get_default_size()
            self.win.set_default_size(700 if scientific else 400,max(510,height))
        self.entry.grab_focus()

    def grid(self,items,mini=False,expand=False):
        grid=Gtk.Grid(column_spacing=5,row_spacing=5,column_homogeneous=True,
                      row_homogeneous=expand)
        grid.set_hexpand(True)
        grid.set_vexpand(expand)
        for i,(text,action) in enumerate(items):
            b=Gtk.Button(label=text)
            b.add_css_class("mini" if mini else "key")
            b.set_hexpand(True)
            b.set_vexpand(expand)
            if action in ("÷","×","−","+","%","sign","^"): b.add_css_class("operator")
            if action=="equals": b.add_css_class("equals")
            if action=="clear": b.add_css_class("clear")
            tips={"mc":"Clear memory","mr":"Recall memory","mplus":"Add current result to memory",
                  "mminus":"Subtract current result from memory","back":"Backspace",
                  "ans":"Insert last answer","clear":"Clear expression","sign":"Change sign",
                  "%":"Convert preceding value to a percentage (divide by 100)","equals":"Calculate"}
            if action in tips: b.set_tooltip_text(tips[action])
            b.connect("clicked",lambda _,a=action:self.action(a))
            grid.attach(b,i%4,i//4,1,1)
        return grid

    def angle_changed(self,button):
        self.degrees=not button.get_active()
        button.set_label("DEG" if self.degrees else "RAD")
        self.changed()

    def history_step(self,delta):
        self.history_page+=delta
        self.refresh_history()

    def reuse_history(self,value):
        self.history_popup.popdown()
        self.set_expression(display(value))

    def refresh_history(self):
        while self.hist_rows.get_first_child() is not None:
            self.hist_rows.remove(self.hist_rows.get_first_child())
        pages=max(1,(len(self.history)+self.page_size-1)//self.page_size)
        self.history_page=max(0,min(self.history_page,pages-1))
        self.hist_page_label.set_label(f"{self.history_page+1} / {pages}")
        self.hist_prev.set_sensitive(self.history_page>0)
        self.hist_next.set_sensitive(self.history_page<pages-1)
        if not self.history:
            self.hist_rows.append(label("No calculations yet.","quiet"))
            return
        start=self.history_page*self.page_size
        for expr,value in list(reversed(self.history))[start:start+self.page_size]:
            b=Gtk.Button()
            b.add_css_class("flat")
            box=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=1)
            a=label(expr,"quiet",1); a.set_ellipsize(Pango.EllipsizeMode.END)
            z=label(display(value),None,1); z.set_ellipsize(Pango.EllipsizeMode.START)
            box.append(a); box.append(z)
            b.set_child(box); b.set_tooltip_text(expr+" = "+display(value))
            b.connect("clicked",lambda _,v=value:self.reuse_history(v))
            self.hist_rows.append(b)

    def clear_history(self):
        self.history.clear(); self.history_page=0; self.refresh_history()

    def set_expression(self,text,pos=None):
        self.editing=True
        self.completed=False
        self.entry.set_text(text)
        self.entry.set_position(len(text) if pos is None else pos)
        self.editing=False
        self.changed()
        self.entry.grab_focus()

    def selection(self):
        bounds=self.entry.get_selection_bounds()
        if bounds and len(bounds)==2: return tuple(sorted(bounds))
        if bounds and len(bounds)==3 and bounds[0]: return tuple(sorted(bounds[1:]))
        pos=self.entry.get_position()
        return pos,pos

    def insert(self,value):
        text=self.entry.get_text()
        if self.completed:
            if value in ("+","-","−","*","×","/","÷","^","^2","%","!"):
                text=display(self.ans); a=b=len(text)
            else:
                text=""; a=b=0
        else:
            a,b=self.selection()
        self.set_expression(text[:a]+value+text[b:],a+len(value))

    def changed(self,*_):
        if self.editing: return
        self.completed=False
        text=self.entry.get_text()
        if not text.strip():
            self.result_value=None; self.result.set_label("0"); self.status.set_label("Ready")
            return
        try:
            self.result_value=calculate(text,self.degrees,self.ans)
            self.result.set_label(display(self.result_value)); self.status.set_label("Preview")
        except CalcError:
            self.result_value=None; self.result.set_label("…"); self.status.set_label("Enter expression")

    def equals(self):
        if self.completed: return
        text=self.entry.get_text().strip()
        if not text: return
        try:
            value=calculate(text,self.degrees,self.ans)
        except CalcError as error:
            self.result_value=None
            self.result.set_label("Error")
            self.status.set_label(str(error))
            self.status.set_tooltip_text(str(error))
            self.entry.grab_focus()
            return
        self.ans=value
        self.result_value=value
        self.result.set_label(display(value)); self.status.set_label("Result")
        self.history.append((text,value)); self.history=self.history[-50:]
        self.history_page=0
        self.refresh_history()
        self.completed=True
        self.entry.grab_focus()

    def copy(self):
        if self.result_value is not None:
            self.win.get_clipboard().set(display(self.result_value))
            self.status.set_label("Copied")

    def action(self,action):
        if action=="equals": self.equals()
        elif action=="clear": self.set_expression("")
        elif action=="back":
            if self.completed: self.set_expression(display(self.ans))
            text=self.entry.get_text(); a,b=self.selection()
            if a==b and a>0: a-=1
            self.set_expression(text[:a]+text[b:],a)
        elif action=="sign":
            text=display(self.ans) if self.completed else self.entry.get_text()
            if text.startswith("-(") and text.endswith(")"):
                self.set_expression(text[2:-1])
            elif text:
                self.set_expression("-("+text+")")
            else: self.set_expression("-")
        elif action=="mc":
            self.memory=Decimal(0); self.memory_label.set_visible(False)
        elif action=="mr":
            self.insert("("+display(self.memory)+")")
        elif action in ("mplus","mminus"):
            if self.result_value is not None:
                try:
                    self.memory=calculate(display(self.memory)+("+" if action=="mplus" else "-")+"("+display(self.result_value)+")")
                    self.memory_label.set_visible(self.memory!=0)
                    self.status.set_label("Memory updated")
                except CalcError as e: self.status.set_label(str(e))
        else: self.insert(action)

    def key_pressed(self,controller,keyval,keycode,mods):
        if keyval==Gdk.KEY_Escape:
            self.set_expression(""); return True
        if keyval==Gdk.KEY_equal:
            self.equals(); return True
        if self.completed and not (mods & (Gdk.ModifierType.CONTROL_MASK|Gdk.ModifierType.ALT_MASK)):
            ch=Gdk.keyval_to_unicode(keyval)
            if ch and chr(ch) in "0123456789.+-*/^%(!":
                self.insert(chr(ch)); return True
        return False

if __name__=="__main__":
    sys.exit(Calculator().run(sys.argv))
