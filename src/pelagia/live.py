#!/usr/bin/env python3
"""60 Hz motion compositor with asynchronous live ASCII geometry and bloom."""
import signal,time,threading
import gi
gi.require_version('Gtk','3.0')
gi.require_version('GtkLayerShell','0.1')
from gi.repository import Gtk,Gdk,GdkPixbuf,GtkLayerShell,GLib
import cairo


def pixbuf(im):
    w,h=im.size
    alpha=im.mode=="RGBA"
    return GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(im.tobytes()),GdkPixbuf.Colorspace.RGB,alpha,8,w,h,w*(4 if alpha else 3))

def run_live(scene,a):
    if not GtkLayerShell.is_supported():raise SystemExit('Requires GTK layer shell / Wayland.')
    win=Gtk.Window();win.set_decorated(False);win.set_accept_focus(False)
    GtkLayerShell.init_for_window(win);GtkLayerShell.set_layer(win,GtkLayerShell.Layer.BOTTOM)
    GtkLayerShell.set_namespace(win,'pelagia-aquarium');GtkLayerShell.set_keyboard_mode(win,GtkLayerShell.KeyboardMode.NONE)
    GtkLayerShell.set_exclusive_zone(win,-1)
    for edge in (GtkLayerShell.Edge.TOP,GtkLayerShell.Edge.BOTTOM,GtkLayerShell.Edge.LEFT,GtkLayerShell.Edge.RIGHT):GtkLayerShell.set_anchor(win,edge,True)
    if a.monitor is not None:
        d=Gdk.Display.get_default()
        if not 0<=a.monitor<d.get_n_monitors():raise ValueError('Invalid monitor index')
        GtkLayerShell.set_monitor(win,d.get_monitor(a.monitor))
    area=Gtk.DrawingArea();win.add(area)
    def input_region(widget):widget.get_window().input_shape_combine_region(cairo.Region(),0,0)
    win.connect('realize',input_region)
    start=time.monotonic();stop=threading.Event();lock=threading.Lock()
    dims=None;latest=None
    def worker():
        nonlocal latest
        while not stop.is_set():
            with lock:d=dims
            if not d:stop.wait(.02);continue
            tick=time.monotonic();t=(tick-start)*a.speed
            w,h=d
            frame=scene.prepare(t,w,h)
            with lock:latest=(t,d,frame)
            stop.wait(max(0,1/a.body_fps-(time.monotonic()-tick)))
    worker_thread=threading.Thread(target=worker,daemon=True)
    cached=None;frame_parts=None
    def draw(widget,cr):
        nonlocal dims,cached,frame_parts
        w,h=widget.get_allocated_width(),widget.get_allocated_height()
        cr.set_source_rgb(0,0,0);cr.paint()
        if w<64 or h<64:return False
        rw=min(a.render_width,w);rh=max(100,round(rw*h/w))
        with lock:
            dims=(rw,rh);r=latest
        if r and r[1]==dims:
            if r is not cached:
                cached=r
                frame=r[2]
                frame_parts=(pixbuf(frame.background),[(layer,pixbuf(layer.image),pixbuf(layer.shadow) if layer.shadow else None) for layer in frame.layers])
            bg,layers=frame_parts
            t=(time.monotonic()-start)*a.speed
            cr.save();cr.scale(w/rw,h/rh)
            Gdk.cairo_set_source_pixbuf(cr,bg,0,0);cr.paint()
            for layer,art,shadow in layers:
                dx,dy=scene.offset(layer.key,t,rw,rh)
                x,y=layer.x+dx,layer.y+dy
                cr.set_operator(cairo.OPERATOR_OVER)
                if shadow:
                    Gdk.cairo_set_source_pixbuf(cr,shadow,x,y);cr.paint()
                cr.set_operator(cairo.OPERATOR_ADD if layer.blend=="add" else cairo.OPERATOR_OVER)
                Gdk.cairo_set_source_pixbuf(cr,art,x,y);cr.paint()
            cr.restore()
        return False
    # GTK frame clock keeps translation synchronized to the display refresh.
    last_draw=0
    def tick(widget,clock):
        nonlocal last_draw
        t=clock.get_frame_time()
        if t-last_draw>=1e6/a.fps-1000:last_draw=t;area.queue_draw()
        return True
    area.connect('draw',draw)
    area.add_tick_callback(tick)
    def quit(*_):stop.set();Gtk.main_quit();return False
    win.connect('destroy',quit)
    GLib.unix_signal_add(GLib.PRIORITY_DEFAULT,signal.SIGINT,quit)
    GLib.unix_signal_add(GLib.PRIORITY_DEFAULT,signal.SIGTERM,quit)
    win.show_all();worker_thread.start();Gtk.main()
