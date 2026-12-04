"""Renderizador low poly con ModernGL: todo son cajas con sombreado plano + filtro bodycam."""
import moderngl
import numpy as np
import pygame

COMUN = """
uniform vec3 u_sol_dir;
uniform vec3 u_sol_color;
uniform vec3 u_ambiente;
uniform vec3 u_niebla_color;
uniform float u_niebla_dens;
uniform vec3 u_cam_pos;
uniform vec3 u_cam_dir;
uniform float u_linterna;
uniform int u_nluces;
uniform vec4 u_luz_pos[8];
uniform vec3 u_luz_color[8];

vec3 sombrear(vec3 base, vec3 n, vec3 p, float emis) {
    vec3 luz = u_ambiente * (0.72 + 0.28 * n.y);
    luz += u_sol_color * max(dot(n, -u_sol_dir), 0.0);
    for (int i = 0; i < 8; i++) {
        if (i >= u_nluces) break;
        vec3 d = u_luz_pos[i].xyz - p;
        float dist = max(length(d), 0.001);
        float at = clamp(1.0 - dist / u_luz_pos[i].w, 0.0, 1.0);
        luz += u_luz_color[i] * at * at * (0.3 + 0.7 * max(dot(n, d / dist), 0.0));
    }
    if (u_linterna > 0.0) {
        vec3 d = p - u_cam_pos;
        float dist = max(length(d), 0.001);
        vec3 dn = d / dist;
        float cono = smoothstep(0.80, 0.965, dot(dn, u_cam_dir));
        float at = 1.0 / (1.0 + 0.03 * dist * dist);
        luz += vec3(1.0, 0.95, 0.84) * u_linterna * (cono * 2.8 + 0.10) * at * max(dot(n, -dn), 0.2);
    }
    vec3 c = mix(base * luz, base * 1.3, emis);
    float dist = length(p - u_cam_pos);
    float f = 1.0 - exp(-pow(dist * u_niebla_dens, 1.4));
    return mix(c, u_niebla_color, clamp(f, 0.0, 1.0) * (1.0 - 0.6 * emis));
}
"""

FS_MUNDO = """
#version 330
in vec3 v_pos;
in vec3 v_normal;
in vec4 v_color;
in float v_emis;
out vec4 f_color;
""" + COMUN + """
void main() {
    f_color = vec4(sombrear(v_color.rgb, normalize(v_normal), v_pos, v_emis), v_color.a);
}
"""

VS_ESTATICO = """
#version 330
uniform mat4 u_vp;
in vec3 in_pos;
in vec3 in_normal;
in vec3 in_color;
in float in_emis;
out vec3 v_pos;
out vec3 v_normal;
out vec4 v_color;
out float v_emis;
void main() {
    v_pos = in_pos;
    v_normal = in_normal;
    v_color = vec4(in_color, 1.0);
    v_emis = in_emis;
    gl_Position = u_vp * vec4(in_pos, 1.0);
}
"""

VS_CAJAS = """
#version 330
uniform mat4 u_vp;
uniform float u_vm;
in vec3 in_pos;
in vec3 in_normal;
in mat4 in_model;
in vec4 in_color;
out vec3 v_pos;
out vec3 v_normal;
out vec4 v_color;
out float v_emis;
void main() {
    vec4 w = in_model * vec4(in_pos, 1.0);
    v_pos = w.xyz;
    v_normal = normalize(mat3(in_model) * in_normal);
    v_color = vec4(in_color.rgb, 1.0);
    v_emis = in_color.a;
    gl_Position = u_vp * w;
    if (u_vm > 0.5) gl_Position.z = gl_Position.z * 0.05 - 0.95 * gl_Position.w;
}
"""

VS_PART = """
#version 330
uniform mat4 u_vp;
in vec3 in_pos;
in vec3 in_normal;
in vec3 in_offset;
in vec3 in_scale;
in vec4 in_color;
in float in_emis;
out vec3 v_pos;
out vec3 v_normal;
out vec4 v_color;
out float v_emis;
void main() {
    v_pos = in_pos * in_scale + in_offset;
    v_normal = in_normal;
    v_color = in_color;
    v_emis = in_emis;
    gl_Position = u_vp * vec4(v_pos, 1.0);
}
"""

VS_QUAD = """
#version 330
in vec2 in_vert;
in vec2 in_uv;
out vec2 v_uv;
void main() { v_uv = in_uv; gl_Position = vec4(in_vert, 0.0, 1.0); }
"""

FS_POST = """
#version 330
uniform sampler2D u_tex;
uniform float u_tiempo;
uniform float u_gas;
uniform float u_dano;
uniform float u_flash;
uniform float u_estatica;
uniform float u_distorsion;
uniform float u_grano;
uniform vec2 u_res;
in vec2 v_uv;
out vec4 f_color;

float hash(vec2 p) {
    p = fract(p * vec2(123.34, 456.21));
    p += dot(p, p + 45.32);
    return fract(p.x * p.y);
}

vec3 muestra(vec2 c, float k) {
    float r2 = dot(c, c);
    vec2 uv = c * (1.0 + k * r2) * 0.5 + 0.5;
    if (uv.x < 0.0 || uv.x > 1.0 || uv.y < 0.0 || uv.y > 1.0) return vec3(0.0);
    return texture(u_tex, uv).rgb;
}

void main() {
    vec2 c = v_uv * 2.0 - 1.0;
    float k = u_distorsion;
    vec2 cz = c / (1.0 + k * 0.7);
    if (u_gas > 0.0)
        cz += vec2(sin(c.y * 9.0 + u_tiempo * 2.3), cos(c.x * 7.0 + u_tiempo * 1.7)) * 0.006 * u_gas;
    vec3 col;
    col.r = muestra(cz, k * 1.05).r;
    col.g = muestra(cz, k).g;
    col.b = muestra(cz, k * 0.95).b;
    if (u_gas > 0.0) {
        vec3 b = vec3(0.0);
        for (int i = 0; i < 6; i++) {
            float a = float(i) * 1.047;
            b += muestra(cz + vec2(cos(a), sin(a)) * 0.012 * u_gas, k);
        }
        col = mix(col, b / 6.0, 0.6 * u_gas);
        col = mix(col, vec3(0.8, 0.82, 0.72) * dot(col, vec3(0.33)) + 0.08, 0.4 * u_gas);
    }
    // gradacion tipo camara corporal: desaturada, contrastada
    float l = dot(col, vec3(0.299, 0.587, 0.114));
    col = mix(vec3(l), col, 0.7);
    col = (col - 0.5) * 1.12 + 0.52;
    col *= vec3(0.97, 1.02, 0.98);
    col += max(col - 0.8, 0.0) * 0.7;
    float g = hash(v_uv * u_res + fract(u_tiempo * 7.13) * 91.0) - 0.5;
    col += g * u_grano;
    col *= 0.965 + 0.035 * sin(v_uv.y * u_res.y * 1.1 + u_tiempo * 9.0);
    float r = length(c);
    col *= smoothstep(1.6, 0.45, r);
    col = mix(col, vec3(0.42, 0.0, 0.0), clamp(u_dano, 0.0, 1.0) * smoothstep(0.2, 1.25, r));
    col += u_flash;
    if (u_estatica > 0.0) {
        float s = hash(floor(v_uv * u_res / 2.0) + floor(u_tiempo * 60.0));
        float banda = step(0.9, hash(vec2(floor(v_uv.y * 40.0), floor(u_tiempo * 24.0))));
        col = mix(col, vec3(s), clamp(u_estatica + banda * 0.4 * u_estatica, 0.0, 1.0));
    }
    f_color = vec4(clamp(col, 0.0, 1.0), 1.0);
}
"""

FS_HUD = """
#version 330
uniform sampler2D u_tex;
in vec2 v_uv;
out vec4 f_color;
void main() { f_color = texture(u_tex, v_uv); }
"""


def _cubo():
    vs = []
    for eje in range(3):
        for signo in (-1, 1):
            n = [0.0, 0.0, 0.0]
            n[eje] = float(signo)
            u = [0.0, 0.0, 0.0]
            u[(eje + 1) % 3] = 1.0
            v = [0.0, 0.0, 0.0]
            v[(eje + 2) % 3] = 1.0
            for a, b in ((-1, -1), (1, -1), (1, 1), (-1, -1), (1, 1), (-1, 1)):
                p = [n[k] * 0.5 + u[k] * a * 0.5 + v[k] * b * 0.5 for k in range(3)]
                vs.append(p + n)
    return np.array(vs, dtype="f4")


CUBO = _cubo()


def malla_cajas(cajas):
    """Hornea una lista de cajas estaticas en un solo arreglo de vertices (pos, normal, color, emis)."""
    if not cajas:
        return np.zeros((0, 10), dtype="f4")
    n = len(cajas)
    C = np.array([c.c for c in cajas], dtype="f4")
    tam = np.array([c.t for c in cajas], dtype="f4")
    col = np.array([c.color for c in cajas], dtype="f4")
    emis = np.array([c.emis for c in cajas], dtype="f4")
    yaw = np.array([c.yaw for c in cajas], dtype="f4")
    V, N = CUBO[:, :3], CUBO[:, 3:]
    loc = V[None, :, :] * tam[:, None, :]
    cy, sy = np.cos(yaw)[:, None], np.sin(yaw)[:, None]
    pos = np.stack([cy * loc[..., 0] + sy * loc[..., 2] + C[:, 0:1],
                    loc[..., 1] + C[:, 1:2],
                    -sy * loc[..., 0] + cy * loc[..., 2] + C[:, 2:3]], axis=-1)
    nor = np.stack([cy * N[None, :, 0] + sy * N[None, :, 2],
                    np.broadcast_to(N[None, :, 1], (n, 36)),
                    -sy * N[None, :, 0] + cy * N[None, :, 2]], axis=-1)
    colores = np.broadcast_to(col[:, None, :], (n, 36, 3))
    em = np.broadcast_to(emis[:, None, None], (n, 36, 1))
    return np.concatenate([pos, nor, colores, em], axis=-1).reshape(-1, 10).astype("f4")


def malla_terreno(ter, color_fn):
    """Triangulos planos del terreno con color por triangulo."""
    H = ter.alturas
    nz, nx = H.shape[0] - 1, H.shape[1] - 1
    xs = ter.x0 + np.arange(nx + 1) * ter.celda
    zs = ter.z0 + np.arange(nz + 1) * ter.celda
    X, Z = np.meshgrid(xs, zs)
    P = np.stack([X, H, Z], axis=-1).astype("f4")
    p00, p10, p11, p01 = P[:-1, :-1], P[:-1, 1:], P[1:, 1:], P[1:, :-1]
    tris = []
    for a, b, c in ((p00, p10, p11), (p00, p11, p01)):
        a, b, c = a.reshape(-1, 3), b.reshape(-1, 3), c.reshape(-1, 3)
        n = np.cross(b - a, c - a)
        n *= np.where(n[:, 1:2] < 0, -1.0, 1.0)
        n /= np.linalg.norm(n, axis=1, keepdims=True)
        centro = (a + b + c) / 3
        col = color_fn(centro[:, 0], centro[:, 2], centro[:, 1], n[:, 1]).astype("f4")
        k = len(a)
        verts = np.stack([a, b, c], axis=1)
        nn = np.broadcast_to(n[:, None, :], (k, 3, 3))
        cc = np.broadcast_to(col[:, None, :], (k, 3, 3))
        ee = np.zeros((k, 3, 1), dtype="f4")
        tris.append(np.concatenate([verts, nn, cc, ee], axis=-1).reshape(-1, 10))
    return np.concatenate(tris).astype("f4")


class Renderizador:
    def __init__(self, ancho, alto):
        self.ancho, self.alto = ancho, alto
        self.ctx = ctx = moderngl.create_context()
        self.p_est = ctx.program(vertex_shader=VS_ESTATICO, fragment_shader=FS_MUNDO)
        self.p_caja = ctx.program(vertex_shader=VS_CAJAS, fragment_shader=FS_MUNDO)
        self.p_part = ctx.program(vertex_shader=VS_PART, fragment_shader=FS_MUNDO)
        self.p_post = ctx.program(vertex_shader=VS_QUAD, fragment_shader=FS_POST)
        self.p_hud = ctx.program(vertex_shader=VS_QUAD, fragment_shader=FS_HUD)

        self.vbo_cubo = ctx.buffer(CUBO.tobytes())
        self.buf_cajas = ctx.buffer(reserve=80 * 4096, dynamic=True)
        self.buf_vm = ctx.buffer(reserve=80 * 256, dynamic=True)
        self.buf_part = ctx.buffer(reserve=44 * 8192, dynamic=True)
        self.buf_trans = ctx.buffer(reserve=44 * 4096, dynamic=True)
        cubo = (self.vbo_cubo, "3f 3f", "in_pos", "in_normal")
        self.vao_cajas = ctx.vertex_array(self.p_caja, [cubo, (self.buf_cajas, "16f 4f/i", "in_model", "in_color")])
        self.vao_vm = ctx.vertex_array(self.p_caja, [cubo, (self.buf_vm, "16f 4f/i", "in_model", "in_color")])
        fmt_p = "3f 3f 4f 1f/i"
        attrs_p = ("in_offset", "in_scale", "in_color", "in_emis")
        self.vao_part = ctx.vertex_array(self.p_part, [cubo, (self.buf_part, fmt_p, *attrs_p)])
        self.vao_trans = ctx.vertex_array(self.p_part, [cubo, (self.buf_trans, fmt_p, *attrs_p)])

        quad = np.array([-1, -1, 0, 0, 1, -1, 1, 0, -1, 1, 0, 1, 1, 1, 1, 1], dtype="f4")
        self.vbo_quad = ctx.buffer(quad.tobytes())
        self.vao_post = ctx.vertex_array(self.p_post, [(self.vbo_quad, "2f 2f", "in_vert", "in_uv")])
        self.vao_hud = ctx.vertex_array(self.p_hud, [(self.vbo_quad, "2f 2f", "in_vert", "in_uv")])

        self.tex_escena = ctx.texture((ancho, alto), 4)
        self.tex_escena.filter = (moderngl.LINEAR, moderngl.LINEAR)
        self.tex_escena.repeat_x = self.tex_escena.repeat_y = False
        self.fbo = ctx.framebuffer(color_attachments=[self.tex_escena],
                                   depth_attachment=ctx.depth_renderbuffer((ancho, alto)))
        self.tex_hud = ctx.texture((ancho, alto), 4)
        self.tex_hud.filter = (moderngl.LINEAR, moderngl.LINEAR)
        self.vao_est = None
        self.vbo_est = None

    # ------------------------------------------------------------------
    def cargar_malla(self, verts):
        if self.vao_est is not None:
            self.vao_est.release()
            self.vbo_est.release()
        self.vbo_est = self.ctx.buffer(np.ascontiguousarray(verts, dtype="f4").tobytes())
        self.vao_est = self.ctx.vertex_array(
            self.p_est, [(self.vbo_est, "3f 3f 3f 1f", "in_pos", "in_normal", "in_color", "in_emis")])

    @staticmethod
    def _u(prog, nombre, valor):
        u = prog.get(nombre, None)
        if u is None:
            return
        if isinstance(valor, np.ndarray):
            u.write(np.ascontiguousarray(valor, dtype="f4").tobytes())
        else:
            u.value = valor

    def _matriz(self, prog, nombre, m):
        u = prog.get(nombre, None)
        if u is not None:
            u.write(np.ascontiguousarray(m.T, dtype="f4").tobytes())

    def _comunes(self, p, e):
        self._matriz(p, "u_vp", e["vp"])
        for nombre in ("u_cam_pos", "u_cam_dir", "u_sol_dir", "u_sol_color", "u_ambiente", "u_niebla_color"):
            self._u(p, nombre, tuple(float(v) for v in e[nombre[2:]]))
        self._u(p, "u_niebla_dens", float(e["niebla_dens"]))
        self._u(p, "u_linterna", float(e["linterna"]))
        self._u(p, "u_nluces", int(e["nluces"]))
        self._u(p, "u_luz_pos", e["luz_pos"])
        self._u(p, "u_luz_color", e["luz_color"])

    def _instancias(self, buf, vao, datos):
        if datos is None or len(datos) == 0:
            return
        datos = np.ascontiguousarray(datos, dtype="f4")
        if datos.nbytes > buf.size:
            buf.orphan(datos.nbytes * 2)
        buf.write(datos.tobytes())
        vao.render(moderngl.TRIANGLES, instances=len(datos))

    def dibujar(self, e):
        ctx = self.ctx
        self.fbo.use()
        cielo = e["cielo"]
        self.fbo.clear(cielo[0], cielo[1], cielo[2], 1.0, depth=1.0)
        ctx.enable(moderngl.DEPTH_TEST)
        ctx.disable(moderngl.BLEND)
        ctx.disable(moderngl.CULL_FACE)
        for p in (self.p_est, self.p_caja, self.p_part):
            self._comunes(p, e)
        self._u(self.p_caja, "u_vm", 0.0)
        if self.vao_est is not None:
            self.vao_est.render(moderngl.TRIANGLES)
        self._instancias(self.buf_cajas, self.vao_cajas, e.get("cajas"))
        self._instancias(self.buf_part, self.vao_part, e.get("opacas"))
        tr = e.get("transparentes")
        if tr is not None and len(tr):
            ctx.enable(moderngl.BLEND)
            ctx.blend_func = moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA
            self.fbo.depth_mask = False
            self._instancias(self.buf_trans, self.vao_trans, tr)
            self.fbo.depth_mask = True
            ctx.disable(moderngl.BLEND)
        vm = e.get("vm")
        if vm is not None and len(vm):
            self._matriz(self.p_caja, "u_vp", e["vp_vm"])
            self._u(self.p_caja, "u_vm", 1.0)
            self._instancias(self.buf_vm, self.vao_vm, vm)
            self._u(self.p_caja, "u_vm", 0.0)

    def post(self, destino, params):
        ctx = self.ctx
        destino.use()
        ctx.disable(moderngl.DEPTH_TEST)
        ctx.disable(moderngl.BLEND)
        self.tex_escena.use(0)
        p = self.p_post
        self._u(p, "u_tex", 0)
        self._u(p, "u_res", (float(self.ancho), float(self.alto)))
        for clave, valor in params.items():
            self._u(p, "u_" + clave, float(valor))
        self.vao_post.render(moderngl.TRIANGLE_STRIP)

    def hud(self, superficie):
        self.tex_hud.write(pygame.image.tobytes(superficie, "RGBA", True))
        ctx = self.ctx
        ctx.enable(moderngl.BLEND)
        ctx.blend_func = moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA
        self.tex_hud.use(0)
        self._u(self.p_hud, "u_tex", 0)
        self.vao_hud.render(moderngl.TRIANGLE_STRIP)
        ctx.disable(moderngl.BLEND)

    def captura(self, ruta, params, superficie_hud=None):
        """Renderiza el cuadro final a un framebuffer propio y lo guarda como PNG (para pruebas)."""
        fbo = self.ctx.simple_framebuffer((self.ancho, self.alto))
        self.post(fbo, params)
        if superficie_hud is not None:
            self.hud(superficie_hud)
        datos = fbo.read(components=3)
        img = pygame.image.frombytes(datos, (self.ancho, self.alto), "RGB", True)
        pygame.image.save(img, ruta)
        fbo.release()
