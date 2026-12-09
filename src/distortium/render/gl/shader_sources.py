class ShaderSources:
    '''Código GLSL (3.30 core) de los programas del backend OpenGL.

    Convenciones compartidas:
    - Las texturas guardan el color con alfa PREMULTIPLICADO (rgb ya multiplicado por a). Así el
      filtrado lineal no deja bordes oscuros y los modos de mezcla (``GLStateCache.BLEND_FUNCS``)
      son simples. Todo color que entra al pipeline (tinte, ``fill_rect``) va premultiplicado.
    - Los vértices de sprites llegan en píxeles de la escena con origen arriba a la izquierda,
      como en pygame (ya con la transformación de modelo de cada sprite, ver ``SpriteQuad``).
      El shader aplica la vista (``u_view``, la cámara: ``Renderer.view``) y después la
      proyección (``u_projection``, ``Matrix3.orthographic``: píxeles -> coordenadas
      normalizadas de OpenGL, y hacia arriba). Las matrices llegan como ``mat3`` afines.
    '''

    SPRITE_VERTEX : str = '''
#version 330 core
layout(location = 0) in vec2 a_position;    // píxeles, origen arriba a la izquierda
layout(location = 1) in vec2 a_uv;
layout(location = 2) in vec4 a_color;       // tinte premultiplicado (incluye el alfa global)

uniform mat3 u_projection;                  // píxeles del destino -> coordenadas normalizadas
uniform mat3 u_view;                        // cámara: escena -> píxeles del destino (identidad por defecto)

out vec2 v_uv;
out vec4 v_color;

void main() {
    gl_Position = vec4((u_projection * u_view * vec3(a_position, 1.0)).xy, 0.0, 1.0);
    v_uv = a_uv;
    v_color = a_color;
}
'''

    SPRITE_FRAGMENT : str = '''
#version 330 core
in vec2 v_uv;
in vec4 v_color;

uniform sampler2D u_texture;

out vec4 frag_color;

void main() {
    frag_color = texture(u_texture, v_uv) * v_color;
}
'''

    # Triángulo que cubre toda la pantalla, generado con gl_VertexID (no necesita buffers).
    # Lo comparten todas las pasadas de pantalla completa (presentación y futuros efectos).
    SCREEN_VERTEX : str = '''
#version 330 core
out vec2 v_uv;

void main() {
    vec2 corner = vec2((gl_VertexID << 1) & 2, gl_VertexID & 2);
    v_uv = corner;
    gl_Position = vec4(corner * 2.0 - 1.0, 0.0, 1.0);
}
'''

    # Presentación: copia el frame tal cual. Un efecto de post-procesado sería otro fragment
    # shader con esta misma entrada (``u_source``, ``v_uv``).
    PRESENT_FRAGMENT : str = '''
#version 330 core
in vec2 v_uv;

uniform sampler2D u_source;

out vec4 frag_color;

void main() {
    frag_color = vec4(texture(u_source, v_uv).rgb, 1.0);
}
'''
