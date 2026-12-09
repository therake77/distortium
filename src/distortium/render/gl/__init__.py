'''Piezas del backend OpenGL (las orquesta ``GLRenderer``).

Este paquete configura PyOpenGL antes de que cualquiera de sus módulos importe ``OpenGL.GL``:
las banderas de PyOpenGL solo tienen efecto si se fijan ANTES de esa importación. Por eso todo
módulo que use OpenGL vive dentro de este paquete (importarlo ejecuta primero este archivo).
'''
import logging

import OpenGL

from distortium.shared.config import Config

# Con la verificación activa PyOpenGL llama a glGetError tras cada función y lanza GLError:
# ideal en desarrollo, pero suma costo a cada llamada. Se desactiva desde Config para la versión final.
OpenGL.ERROR_CHECKING = Config.GL_ERROR_CHECKING

# El backend no usa numpy (los buffers son array/ctypes): se calla el aviso de PyOpenGL
# "Unable to import ...NumpyHandler" que sale al no encontrarlo.
logging.getLogger("OpenGL.plugins").setLevel(logging.ERROR)
