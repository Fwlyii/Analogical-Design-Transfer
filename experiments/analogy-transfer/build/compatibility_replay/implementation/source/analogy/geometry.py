"""Measure SVG layers with the same librsvg engine used for PNG export.

Bounds include stroke and text. librsvg does not subtract clipping paths;
findings are conservative geometry checks, not an occlusion/readability score.
"""
import ctypes as C
import ctypes.util

class Rectangle(C.Structure):
    _fields_=[('x',C.c_double),('y',C.c_double),('width',C.c_double),('height',C.c_double)]

def layer_bounds(svg_bytes,identifiers,width=1600,height=1150):
    lib=C.CDLL(ctypes.util.find_library('rsvg-2'))
    objects=C.CDLL(ctypes.util.find_library('gobject-2.0'))
    lib.rsvg_handle_new_from_data.argtypes=[C.c_char_p,C.c_size_t,C.c_void_p]
    lib.rsvg_handle_new_from_data.restype=C.c_void_p
    lib.rsvg_handle_get_geometry_for_layer.argtypes=[C.c_void_p,C.c_char_p,C.POINTER(Rectangle),C.POINTER(Rectangle),C.POINTER(Rectangle),C.c_void_p]
    lib.rsvg_handle_get_geometry_for_layer.restype=C.c_int
    objects.g_object_unref.argtypes=[C.c_void_p]
    handle=lib.rsvg_handle_new_from_data(svg_bytes,len(svg_bytes),None)
    if not handle:raise ValueError('Cannot measure SVG geometry')
    viewport=Rectangle(0,0,width,height);result=[]
    try:
        for identifier in identifiers:
            ink=Rectangle();logical=Rectangle()
            if not lib.rsvg_handle_get_geometry_for_layer(handle,('#'+identifier).encode(),C.byref(viewport),C.byref(ink),C.byref(logical),None):
                raise ValueError('Cannot measure layer '+identifier)
            result.append(dict(id=identifier,x=ink.x,y=ink.y,width=ink.width,height=ink.height))
    finally:objects.g_object_unref(handle)
    return result
