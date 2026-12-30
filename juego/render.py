"""Renderizador low poly con ModernGL: todo son cajas con sombreado plano + filtro bodycam.

Tuberia por cuadro:
  1. sombras del sol (mapa de profundidad ortografico alineado con sol_dir, centrado en la camara)
  2. escena en HDR (RGBA16F): sombreado lineal, cielo procedural, particulas, viewmodel
  3. bloom (paso de brillo + desenfoque separable a 1/2, 1/4, 1/8) y mapeo de tonos ACES -> tex_escena (LDR)
  4. post(): filtro bodycam sobre tex_escena (sin cambios de interfaz)
"""
import time

import moderngl
import numpy as np
import pygame

from . import mallas
from . import relieve as relieve_mod

SOMBRA_RES = 1536
SOMBRA_RADIO = 75.0      # media extension (m) de la caja de sombras
SOMBRA_PROF = 260.0      # media profundidad (m) a lo largo del sol
SUELO_RES = 1024
PBR = True               # Iluminacion: PBR (Cook-Torrance) / Simple (la de siempre)
RELIEVE = True           # Normal maps (relieve por material) / superficies planas
INSTANCING = True        # Escenario con instancing (+ vegetacion menuda) / todo horneado en una malla
HIERBA_R = 55.0          # metros: hasta donde se dibuja la vegetacion menuda
LOD_ESTATICO_D = 65.0    # metros: utileria y vehiculos estaticos pasan a su version simple

COMUN = """
uniform vec3 u_sol_dir;
uniform vec3 u_sol_color;
uniform vec3 u_ambiente;
uniform vec3 u_niebla_color;
uniform vec3 u_cielo;
uniform float u_niebla_dens;
uniform float u_dia;
uniform vec3 u_cam_pos;
uniform vec3 u_cam_dir;
uniform float u_linterna;
uniform int u_nluces;
uniform vec4 u_luz_pos[8];
uniform vec3 u_luz_color[8];
uniform float u_niebla_mov;   // modo terror: niebla a jirones y cielo plano
uniform float u_t;

vec3 cielo_g(vec3 d, float k_disco);
vec3 cielo_base(vec3 d) { return cielo_g(d, 1.0); }

vec3 cielo_g(vec3 d, float k_disco) {
    // gradiente horizonte -> cenit + resplandor del sol (sin disco ni nubes): tambien es el color de la niebla
    float y = d.y;
    vec3 hor = u_niebla_color;
    vec3 zen = u_cielo * mix(vec3(0.30, 0.42, 0.85), vec3(0.42, 0.52, 0.95), u_dia);
    zen = mix(zen, hor, u_niebla_mov);
    float t = pow(clamp(y, 0.0, 1.0), 0.5);
    vec3 c = mix(hor, zen, t);
    c *= 1.0 - 0.12 * clamp(-y * 4.0, 0.0, 1.0);
    vec3 s = -u_sol_dir;
    float mu = max(dot(d, s), 0.0);
    float sobre = smoothstep(-0.25, 0.05, s.y);
    float banda = 1.0 - t;
    vec3 glow = u_sol_color * (0.10 * pow(mu, 3.0) * (0.4 + banda)
                               + k_disco * (0.45 * pow(mu, 24.0) + 0.6 * pow(mu, 300.0)));
    c += glow * mix(0.18, 1.0, u_dia) * sobre * (1.0 - 0.9 * u_niebla_mov);
    return c;
}
"""

MATERIAL = """
// (rugosidad, metal) de los presets de instancia (misma tabla que mallas.PRESET_RM)
const vec2 PRESETS[10] = vec2[10](vec2(0.75, 0.0), vec2(0.25, 1.0), vec2(0.55, 1.0), vec2(0.35, 0.0),
    vec2(0.5, 0.0), vec2(0.92, 0.0), vec2(0.06, 0.0), vec2(0.97, 0.0), vec2(0.5, 0.0), vec2(0.3, 1.0));
const float PRESET_REL[10] = float[10](14.0, 5.0, 5.0, 0.0, 12.0, 4.0, 0.0, 7.0, 8.0, 5.0);
// (rugosidad, metal, capa de relieve)
vec3 decod_mat(float enc, vec3 def) {
    if (enc < 0.5) return def;
    float e = floor(enc - 1.0 + 0.5);
    float rel = floor(e / 200000.0 + 1e-5);
    e -= rel * 200000.0;
    float metal = floor(e / 1000.0 + 1e-4);
    return vec3((e - metal * 1000.0) / 100.0, metal / 100.0, rel);
}
"""

SOMBREAR = """
uniform sampler2DShadow u_sombra;
uniform mat4 u_sombra_mat;
uniform vec4 u_sombra_par;   // texel uv, radio (texeles), fuerza, desplazamiento normal (m)
uniform sampler2D u_suelo;
uniform vec4 u_suelo_par;    // x0, z0, 1/ancho, 1/largo
uniform vec3 u_suelo_y;      // ymin, rango, activo
uniform float u_emis_k;

float sombra_sol(vec3 p, vec3 n, float ndl) {
    if (u_sombra_par.z <= 0.0) return 1.0;
    float off = u_sombra_par.w * (1.5 - ndl);
    vec3 sp = (u_sombra_mat * vec4(p + n * off, 1.0)).xyz;
    vec2 e = min(sp.xy, 1.0 - sp.xy);
    float borde = smoothstep(0.0, 0.08, min(e.x, e.y)) * step(sp.z, 1.0) * step(0.0, sp.z);
    if (borde <= 0.0) return 1.0;
    float tx = u_sombra_par.x * u_sombra_par.y;
    float z = sp.z - 0.00012 - 0.00025 * clamp(sqrt(1.0 - ndl * ndl) / max(ndl, 0.05), 0.0, 6.0);
    // 4 muestras con PCF bilineal por hardware (equivale a ~4x4 texeles)
    float s = texture(u_sombra, vec3(sp.xy + vec2(-0.8, -0.3) * tx, z))
            + texture(u_sombra, vec3(sp.xy + vec2(0.3, -0.8) * tx, z))
            + texture(u_sombra, vec3(sp.xy + vec2(0.8, 0.3) * tx, z))
            + texture(u_sombra, vec3(sp.xy + vec2(-0.3, 0.8) * tx, z));
    s *= 0.25;
    return mix(1.0, s, borde * u_sombra_par.z);
}

float oclusion(vec3 p, vec3 n) {
    float w = (1.0 - smoothstep(0.55, 0.95, n.y)) * u_suelo_y.z;
    if (w <= 0.0) return 1.0;
    vec2 uv = (p.xz - u_suelo_par.xy) * u_suelo_par.zw;
    if (uv.x < 0.0 || uv.y < 0.0 || uv.x > 1.0 || uv.y > 1.0) return 1.0;
    float d = texture(u_suelo, uv).r;
    if (d > 0.9999) return 1.0;
    float h = p.y - (u_suelo_y.x + d * u_suelo_y.y);
    float ao = mix(0.38, 1.0, smoothstep(-0.1, 1.5, h));
    return mix(1.0, ao, w);
}

uniform float u_pbr;

const float PI = 3.14159265;

// GGX * Smith (visibilidad) * pi: brdf especular en las mismas unidades que el difuso (sin 1/pi)
vec3 especular(vec3 n, vec3 v, vec3 l, float ndl, float ndv, float a, vec3 f0) {
    vec3 h = normalize(l + v);
    float ndh = max(dot(n, h), 0.0);
    float a2 = a * a;
    float dd = ndh * ndh * (a2 - 1.0) + 1.0;
    float D = a2 / (dd * dd);
    float k = a * 0.5;
    float vis = 0.25 / ((ndl * (1.0 - k) + k) * (ndv * (1.0 - k) + k));
    float vh = max(dot(v, h), 0.0);
    vec3 F = f0 + (1.0 - f0) * pow(1.0 - vh, 5.0);
    return D * vis * F;
}

// aproximacion analitica de la integral del entorno (Karis)
vec2 env_brdf(float r, float ndv) {
    const vec4 c0 = vec4(-1.0, -0.0275, -0.572, 0.022);
    const vec4 c1 = vec4(1.0, 0.0425, 1.04, -0.04);
    vec4 rr = r * c0 + c1;
    float a004 = min(rr.x * rr.x, exp2(-9.28 * ndv)) * rr.x + rr.y;
    return vec2(-1.04, 1.04) * a004 + rr.zw;
}

// lo que se refleja: cielo arriba, suelo abajo; mas rugoso = mas parecido a la luz ambiente difusa
vec3 entorno(vec3 r, float rug, vec3 suelo) {
    // sin el resplandor estrecho del sol: ese brillo ya lo pone el especular directo
    vec3 cielo = cielo_g(normalize(vec3(r.x, max(r.y, 0.02), r.z)), 0.0);
    float abajo = smoothstep(0.12, -0.12, r.y);
    vec3 c = mix(cielo, suelo * 1.15, abajo);
    vec3 difuso = mix(suelo, u_ambiente, r.y * 0.5 + 0.5);
    return mix(c, difuso, clamp(rug * 1.1 - 0.05, 0.0, 0.92));
}

vec3 sombrear_pbr(vec3 base, vec3 n, vec3 p, vec3 v, float dist, float rug, float metal) {
    vec3 l = -u_sol_dir;
    float ao = oclusion(p, n);
    rug = clamp(rug, 0.04, 1.0);
    float a = max(rug * rug, 0.02);
    vec3 f0 = mix(vec3(0.04), base, metal);
    vec3 alb = base * (1.0 - metal);
    float ndv = max(dot(n, v), 1e-3);
    if (dot(n, v) < 0.0) n = normalize(n - v * dot(n, v) * 1.01);     // caras vistas de lado
    ndv = max(dot(n, v), 1e-3);
    // ambiente: difuso hemisferico + reflejo del entorno con la integral analitica
    vec3 suelo = u_ambiente * vec3(0.36, 0.33, 0.30) + u_sol_color * 0.05 * max(l.y, 0.0);
    vec2 ab = env_brdf(rug, ndv);
    vec3 fa = f0 * ab.x + ab.y;
    vec3 c = alb * mix(suelo, u_ambiente, n.y * 0.5 + 0.5) * ao * (1.0 - fa);
    float ndl = dot(n, l);
    float sh = 1.0;
    if (ndl > 0.0) {
        sh = sombra_sol(p, n, ndl);
        vec3 sol = u_sol_color * sh * mix(0.85, 1.0, ao);
        vec3 ks = especular(n, v, l, ndl, ndv, a, f0);
        float fd = 1.0 - pow(1.0 - ndl, 5.0) * 0.04;
        c += (alb * fd + PI * ks) * sol * ndl;
    } else if (u_sombra_par.z > 0.0) {
        sh = 0.0;
    }
    vec3 r = reflect(-v, n);
    float occ_esp = ao * mix(0.4, 1.0, sh) * smoothstep(-0.35, 0.15, dot(r, n) + 0.15);
    c += entorno(r, rug, suelo) * fa * occ_esp;
    for (int i = 0; i < 8; i++) {
        if (i >= u_nluces) break;
        vec3 d = u_luz_pos[i].xyz - p;
        float dl = max(length(d), 0.001);
        vec3 ld = d / dl;
        float at = clamp(1.0 - dl / u_luz_pos[i].w, 0.0, 1.0);
        vec3 E = u_luz_color[i] * at * at * mix(0.7, 1.0, ao);
        float nl = max(dot(n, ld), 0.0);
        c += alb * E * (0.3 + 0.7 * nl);
        if (nl > 0.0) c += PI * especular(n, v, ld, nl, ndv, a, f0) * E * nl;
    }
    if (u_linterna > 0.0) {
        vec3 dn = -v;
        float cd = dot(dn, u_cam_dir);
        float cono = smoothstep(0.86, 0.975, cd);
        float halo = smoothstep(0.70, 0.88, cd) * 0.35;
        float at = 1.0 / (1.0 + 0.007 * dist * dist);
        vec3 E = vec3(1.0, 0.92, 0.75) * u_linterna * ((cono * 3.6 + halo) + 0.08) * at;
        c += alb * E * max(ndv, 0.25);
        // la linterna sale de la camara: brillo de retorno en metal, vidrio y sangre
        vec3 lf = normalize(v + u_cam_dir * 0.0 + vec3(0.0, -0.08, 0.0));
        float nlf = max(dot(n, lf), 0.0);
        if (nlf > 0.0) c += PI * especular(n, v, lf, nlf, ndv, a, f0) * E * nlf * 0.6;
    }
    return c;
}

vec3 sombrear_simple(vec3 base, vec3 n, vec3 p, vec3 v, float dist);
vec3 niebla(vec3 c, vec3 p, vec3 v, float dist, float emis);

vec3 sombrear(vec3 base_srgb, vec3 n, vec3 p, float emis, vec2 rm) {
    vec3 base = pow(max(base_srgb, vec3(0.0)), vec3(2.2));
    vec3 v = u_cam_pos - p;
    float dist = max(length(v), 0.001);
    v /= dist;
    vec3 c;
    if (u_pbr > 0.5) {
        c = mix(sombrear_pbr(base, n, p, v, dist, rm.x, rm.y), base * u_emis_k, emis);
    } else {
        c = mix(sombrear_simple(base, n, p, v, dist), base * u_emis_k, emis);
    }
    return niebla(c, p, v, dist, emis);
}

vec3 sombrear_simple(vec3 base, vec3 n, vec3 p, vec3 v, float dist) {
    vec3 l = -u_sol_dir;
    float ao = oclusion(p, n);
    // ambiente hemisferico: cielo arriba, rebote calido del suelo abajo
    vec3 suelo = u_ambiente * vec3(0.36, 0.33, 0.30) + u_sol_color * 0.05 * max(l.y, 0.0);
    vec3 luz = mix(suelo, u_ambiente, n.y * 0.5 + 0.5) * ao;
    float ndl = dot(n, l);
    vec3 spec = vec3(0.0);
    if (ndl > 0.0) {
        float sh = sombra_sol(p, n, ndl);
        vec3 sol = u_sol_color * sh * mix(0.85, 1.0, ao);
        luz += sol * ndl;
        vec3 h = normalize(l + v);
        spec = sol * pow(max(dot(n, h), 0.0), 28.0) * 0.07 * ndl;
    }
    for (int i = 0; i < 8; i++) {
        if (i >= u_nluces) break;
        vec3 d = u_luz_pos[i].xyz - p;
        float dl = max(length(d), 0.001);
        float at = clamp(1.0 - dl / u_luz_pos[i].w, 0.0, 1.0);
        luz += u_luz_color[i] * at * at * (0.3 + 0.7 * max(dot(n, d / dl), 0.0)) * mix(0.7, 1.0, ao);
    }
    if (u_linterna > 0.0) {
        vec3 dn = -v;
        float cd = dot(dn, u_cam_dir);
        float cono = smoothstep(0.86, 0.975, cd);          // haz central
        float halo = smoothstep(0.70, 0.88, cd) * 0.35;     // derrame alrededor
        float at = 1.0 / (1.0 + 0.007 * dist * dist);
        luz += vec3(1.0, 0.92, 0.75) * u_linterna * ((cono * 3.6 + halo) + 0.08) * at * max(dot(n, -dn), 0.25);
    }
    return base * luz + spec;
}

vec3 niebla(vec3 c, vec3 p, vec3 v, float dist, float emis) {
    // niebla: el exponente extra compensa que la mezcla en espacio lineal se ve mas densa que en sRGB
    float dens = u_niebla_dens;
    vec3 nieb = cielo_base(-v);
    if (u_niebla_mov > 0.0) {
        vec3 q = p * 0.11 + vec3(u_t * 0.07, 0.0, u_t * 0.045);
        float nz = sin(q.x * 1.7 + sin(q.z * 1.3 + u_t * 0.05)) * sin(q.z * 1.9 + q.y * 0.8 + sin(q.x * 0.9));
        dens *= 1.0 + 0.32 * nz * u_niebla_mov;
        dens *= 1.0 + 0.3 * u_niebla_mov * clamp(1.0 - p.y / 6.0, 0.0, 1.0);
        if (u_linterna > 0.0) {
            float cdl = dot(-v, u_cam_dir);
            nieb += vec3(1.0, 0.92, 0.75) * smoothstep(0.80, 0.985, cdl) * 0.09 * u_linterna
                  * min(dist, 14.0) / 14.0 * u_niebla_mov;
        }
    }
    float f = 1.0 - exp(-pow(dist * dens, 1.4));
    f = pow(clamp(f, 0.0, 1.0), 1.7);
    return mix(c, nieb, f * (1.0 - 0.6 * emis));
}
"""

RELIEVE_GLSL = """
uniform sampler2DArray u_nmap;
uniform float u_relieve_on;
// por capa: metros por repeticion, fuerza del relieve, oscurecimiento de cavidades
const float R_ESCALA[15] = float[15](1.0, 1.6, 3.4, 0.8, 0.12, 0.35, 1.2, 1.4, 0.18, 0.9, 0.5, 1.0, 0.2, 0.25, 0.8);
const float R_FUERZA[15] = float[15](0.0, 0.8, 1.0, 0.75, 0.8, 0.6, 0.9, 1.0, 0.5, 1.0, 0.8, 1.0, 0.6, 0.8, 0.6);
const float R_CAVIDAD[15] = float[15](0.0, 0.25, 0.16, 0.3, 0.3, 0.1, 0.3, 0.45, 0.15, 0.45, 0.35, 0.2, 0.1, 0.3, 0.2);

// normal map triplanar en el espacio local del objeto (no "resbala" al moverse) con mezcla whiteout
vec3 relieve(vec3 n_mundo, inout vec3 col) {
    int k = int(v_mat.z + 0.5);
    float dist = length(u_cam_pos - v_pos);
    float f = R_FUERZA[k] * (1.0 - smoothstep(35.0, 90.0, dist));
    if (f <= 0.002) return n_mundo;
    vec3 p = v_lpos / R_ESCALA[k];
    vec3 nl = normalize(v_lnor);
    vec3 w = pow(abs(nl), vec3(4.0));
    w /= (w.x + w.y + w.z);
    float capa = float(k);
    vec4 tx = texture(u_nmap, vec3(p.zy, capa));
    vec4 ty = texture(u_nmap, vec3(p.xz, capa));
    vec4 tz = texture(u_nmap, vec3(p.xy, capa));
    vec3 nx = tx.xyz * 2.0 - 1.0;
    vec3 ny = ty.xyz * 2.0 - 1.0;
    vec3 nz = tz.xyz * 2.0 - 1.0;
    nx.xy *= f; ny.xy *= f; nz.xy *= f;
    vec3 sg = sign(nl);
    nx.x *= sg.x; ny.x *= sg.y; nz.x *= -sg.z;
    nx = vec3(nx.xy + nl.zy, abs(nx.z) * nl.x);
    ny = vec3(ny.xy + nl.xz, abs(ny.z) * nl.y);
    nz = vec3(nz.xy + nl.xy, abs(nz.z) * nl.z);
    vec3 n = normalize(nx.zyx * w.x + ny.xzy * w.y + nz.xyz * w.z);
    float h = tx.a * w.x + ty.a * w.y + tz.a * w.z;
    col *= mix(1.0, 0.55 + 0.9 * h, R_CAVIDAD[k] * f / max(R_FUERZA[k], 1e-3));
    vec3 r = normalize(v_rot * n);
    // no voltear la cara: el relieve solo inclina la normal geometrica
    return dot(r, n_mundo) > 0.05 ? r : n_mundo;
}
"""

FS_MUNDO = """
#version 330
in vec3 v_pos;
in vec3 v_normal;
in vec4 v_color;
in float v_emis;
in vec3 v_mat;
in vec3 v_lpos;
in vec3 v_lnor;
in mat3 v_rot;
out vec4 f_color;
""" + COMUN + SOMBREAR + RELIEVE_GLSL + """
void main() {
    vec3 col = v_color.rgb;
    vec3 n = normalize(v_normal);
    if (u_relieve_on > 0.5 && v_mat.z > 0.5) n = relieve(n, col);
    f_color = vec4(sombrear(col, n, v_pos, v_emis, v_mat.xy), v_color.a);
}
"""

VS_ESTATICO = """
#version 330
uniform mat4 u_vp;
invariant gl_Position;
in vec3 in_pos;
in vec3 in_normal;
in vec3 in_color;
in float in_emis;
in float in_mat;
out vec3 v_pos;
out vec3 v_normal;
out vec4 v_color;
out float v_emis;
out vec3 v_mat;
out vec3 v_lpos;
out vec3 v_lnor;
out mat3 v_rot;
""" + MATERIAL + """
void main() {
    v_pos = in_pos;
    v_normal = in_normal;
    v_color = vec4(in_color, 1.0);
    v_emis = in_emis;
    v_mat = decod_mat(in_mat, vec3(0.85, 0.0, 1.0));     // sin material: concreto/yeso
    v_lpos = in_pos;
    v_lnor = in_normal;
    v_rot = mat3(1.0);
    gl_Position = u_vp * vec4(in_pos, 1.0);
}
"""

VS_CAJAS = """
#version 330
uniform mat4 u_vp;
uniform float u_vm;
uniform float u_ondear;      // vegetacion: se mece con el viento y se encoge al borde de su distancia
uniform float u_t;
uniform vec3 u_cam_pos;
uniform float u_hierba_r;
invariant gl_Position;
in vec3 in_pos;
in vec3 in_normal;
in vec3 in_vcol;
in float in_vmat;
in mat4 in_model;
in vec4 in_color;
out vec3 v_pos;
out vec3 v_normal;
out vec4 v_color;
out float v_emis;
out vec3 v_mat;
out vec3 v_lpos;
out vec3 v_lnor;
out mat3 v_rot;
""" + MATERIAL + """
void main() {
    vec4 w;
    if (u_ondear > 0.5) {
        vec3 o = in_model[3].xyz;
        float k = 1.0 - smoothstep(u_hierba_r * 0.65, u_hierba_r, distance(o, u_cam_pos));
        w = in_model * vec4(in_pos * k, 1.0);
        float h = max(w.y - o.y, 0.0);
        vec2 viento = vec2(sin(u_t * 1.6 + o.x * 0.31 + o.z * 0.17) + 0.4 * sin(u_t * 3.7 + o.z * 0.9),
                           cos(u_t * 1.2 + o.z * 0.27) * 0.6);
        w.xz += viento * 0.09 * h * h / 0.18;
    } else {
        w = in_model * vec4(in_pos, 1.0);
    }
    v_pos = w.xyz;
    mat3 m = mat3(in_model);
    // normales con escala no uniforme: M * (n / s^2) equivale a la inversa transpuesta para M = R*S
    vec3 s2 = max(vec3(dot(m[0], m[0]), dot(m[1], m[1]), dot(m[2], m[2])), vec3(1e-8));
    v_normal = normalize(m * (in_normal / s2));
    // espacio local escalado (en metros, sin rotacion): ahi se proyecta el normal map
    vec3 s = sqrt(s2);
    v_lpos = in_pos * s;
    v_lnor = in_normal / s;
    v_rot = mat3(m[0] / s.x, m[1] / s.y, m[2] / s.z);
    v_color = vec4(in_color.rgb * in_vcol, 1.0);
    // alfa = emisivo + 10 * preset (el tipo de malla ya lo quito el renderizador)
    float pr = floor(in_color.a / 10.0 + 1e-4);
    v_emis = in_color.a - pr * 10.0;
    int ip = int(clamp(pr, 0.0, 9.0));
    v_mat = ip > 0 ? vec3(PRESETS[ip], PRESET_REL[ip]) : decod_mat(in_vmat, vec3(0.75, 0.0, 14.0));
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
out vec3 v_mat;
out vec3 v_lpos;
out vec3 v_lnor;
out mat3 v_rot;
void main() {
    v_pos = in_pos * in_scale + in_offset;
    v_normal = in_normal;
    v_color = in_color;
    v_emis = in_emis;
    // sangre (rojo dominante, oscura): humeda y brillante; lo demas (polvo, casquillos, humo) mate
    vec3 c = in_color.rgb;
    float sangre = step(c.g * 2.2 + 0.02, c.r) * step(c.b * 2.2 + 0.02, c.r);
    v_mat = vec3(mix(vec2(0.85, 0.0), vec2(0.18, 0.0), sangre), 0.0);
    v_lpos = v_pos;
    v_lnor = in_normal;
    v_rot = mat3(1.0);
    gl_Position = u_vp * vec4(v_pos, 1.0);
}
"""

# --- solo profundidad (sombras / altura del suelo) ---
VS_SOMBRA_EST = """
#version 330
uniform mat4 u_vp;
invariant gl_Position;
in vec3 in_pos;
void main() { gl_Position = u_vp * vec4(in_pos, 1.0); }
"""

VS_SOMBRA_CAJA = """
#version 330
uniform mat4 u_vp;
invariant gl_Position;
in vec3 in_pos;
in mat4 in_model;
in vec4 in_color;
void main() {
    vec4 w = in_model * vec4(in_pos, 1.0);
    gl_Position = u_vp * w;
    float emis = in_color.a - 10.0 * floor(in_color.a / 10.0 + 1e-4);
    if (emis > 0.5) gl_Position = vec4(0.0, 0.0, -2.0, 1.0);  // trazadoras / emisivos no proyectan
}
"""

FS_VACIO = """
#version 330
void main() {}
"""

VS_SUELO = """
#version 330
uniform mat4 u_vp;
in vec3 in_pos;
in vec3 in_normal;
out float v_ny;
void main() { v_ny = in_normal.y; gl_Position = u_vp * vec4(in_pos, 1.0); }
"""

FS_SUELO = """
#version 330
in float v_ny;
void main() { if (v_ny < 0.35) discard; }
"""

# --- cielo ---
VS_CIELO = """
#version 330
in vec2 in_vert;
in vec2 in_uv;
out vec2 v_ndc;
void main() { v_ndc = in_vert; gl_Position = vec4(in_vert, 1.0, 1.0); }
"""

FS_CIELO = """
#version 330
uniform mat4 u_inv_vp;
uniform float u_tiempo;
uniform float u_nubes;
uniform float u_astros;
uniform sampler2D u_ruido;
in vec2 v_ndc;
out vec4 f_color;
""" + COMUN + """
float h21(vec2 p) {
    p = fract(p * vec2(123.34, 456.21));
    p += dot(p, p + 45.32);
    return fract(p.x * p.y);
}
float h31(vec3 p) {
    p = fract(p * vec3(0.1031, 0.1030, 0.0973));
    p += dot(p, p.yzx + 33.33);
    return fract((p.x + p.y) * p.z);
}
float fbm(vec2 p, int oct) {
    float r = 0.0, a = 0.5;
    for (int i = 0; i < 5; i++) {
        if (i >= oct) break;
        r += a * texture(u_ruido, p * (1.0 / 64.0)).r;
        p = mat2(1.6, 1.2, -1.2, 1.6) * p + 7.3;
        a *= 0.5;
    }
    return r;
}
void main() {
    vec4 w = u_inv_vp * vec4(v_ndc, 1.0, 1.0);
    vec3 d = normalize(w.xyz / w.w - u_cam_pos);
    vec3 col = cielo_base(d);
    vec3 s = -u_sol_dir;
    float mu = dot(d, s);
    float noche = 1.0 - u_dia;
    float arriba = smoothstep(-0.01, 0.03, d.y);
    // disco del sol / luna
    float disco_sol = smoothstep(0.99975, 0.99988, mu) * u_dia;
    float disco_luna = smoothstep(0.99982, 0.99990, mu) * noche;
    vec3 astro = u_sol_color * 22.0 * disco_sol
               + vec3(0.80, 0.86, 1.0) * (2.2 * disco_luna + 0.05 * pow(max(mu, 0.0), 400.0) * noche);
    astro *= arriba;
    // estrellas
    vec3 est = vec3(0.0);
    if (noche > 0.01 && d.y > 0.0) {
        vec3 q = d * 260.0;
        vec3 id = floor(q);
        float h = h31(id);
        if (h > 0.985) {
            vec3 cen = id + 0.5 + (vec3(h31(id + 3.1), h31(id + 7.7), h31(id + 1.3)) - 0.5) * 0.5;
            float k = smoothstep(0.42, 0.0, length(q - cen));
            float tw = 0.65 + 0.35 * sin(u_tiempo * (2.0 + h * 9.0) + h * 80.0);
            float b = pow(h31(id + 9.9), 6.0) * 2.2 + 0.18;
            est = vec3(0.85, 0.9, 1.0) * k * b * tw * noche * smoothstep(0.02, 0.25, d.y);
        }
    }
    // nubes: fbm sobre un plano
    float a_nub = 0.0;
    if (d.y > 0.0 && u_nubes > 0.0) {
        vec2 uv = d.xz / (d.y + 0.10) * 1.4 + vec2(u_tiempo * 0.006, u_tiempo * 0.002);
        float n1 = fbm(uv, 5);
        float cob = smoothstep(0.62 - 0.32 * u_nubes, 0.92 - 0.2 * u_nubes, n1);
        if (cob > 0.0) {
            float n2 = fbm(uv + normalize(s.xz + 1e-4) * 0.12, 3);
            float lit = clamp((n1 - n2 - 0.0625) * 4.0 + 0.55, 0.0, 1.0);
            float frente = pow(max(mu, 0.0), 6.0);
            vec3 sombra_n = mix(u_niebla_color, u_cielo, 0.4) * mix(0.55, 0.8, u_dia);
            vec3 luz_n = u_sol_color * mix(0.12, 0.55, u_dia) * (0.35 + 0.65 * lit) * (1.0 + 2.5 * frente)
                       + u_niebla_color * 0.35;
            vec3 nube = mix(sombra_n, luz_n, lit);
            a_nub = cob * smoothstep(0.0, 0.28, d.y) * 0.9;
            col = mix(col, nube, a_nub);
        }
    }
    col += (astro + est) * (1.0 - a_nub * 0.92) * u_astros;
    if (u_linterna > 0.0 && u_niebla_mov > 0.0)
        col += vec3(1.0, 0.92, 0.75) * smoothstep(0.80, 0.985, dot(d, u_cam_dir)) * 0.09 * u_linterna;
    f_color = vec4(col, 1.0);
}
"""

VS_QUAD = """
#version 330
in vec2 in_vert;
in vec2 in_uv;
out vec2 v_uv;
void main() { v_uv = in_uv; gl_Position = vec4(in_vert, 0.0, 1.0); }
"""

# --- bloom + tonos ---
FS_BRILLO = """
#version 330
uniform sampler2D u_tex;
uniform vec2 u_texel;
uniform float u_umbral;
in vec2 v_uv;
out vec4 f_color;
void main() {
    vec3 c = vec3(0.0);
    c += texture(u_tex, v_uv + u_texel * vec2(-0.5, -0.5)).rgb;
    c += texture(u_tex, v_uv + u_texel * vec2(0.5, -0.5)).rgb;
    c += texture(u_tex, v_uv + u_texel * vec2(-0.5, 0.5)).rgb;
    c += texture(u_tex, v_uv + u_texel * vec2(0.5, 0.5)).rgb;
    c = min(c * 0.25, vec3(24.0));
    float l = max(max(c.r, c.g), c.b);
    float k = clamp(l - u_umbral + 0.5, 0.0, 1.0);
    k = k * k * 0.5;
    float b = max(k, l - u_umbral) / max(l, 1e-4);
    f_color = vec4(c * b, 1.0);
}
"""

FS_BAJAR = """
#version 330
uniform sampler2D u_tex;
uniform vec2 u_texel;
in vec2 v_uv;
out vec4 f_color;
void main() {
    vec3 c = texture(u_tex, v_uv + u_texel * vec2(-0.5, -0.5)).rgb
           + texture(u_tex, v_uv + u_texel * vec2(0.5, -0.5)).rgb
           + texture(u_tex, v_uv + u_texel * vec2(-0.5, 0.5)).rgb
           + texture(u_tex, v_uv + u_texel * vec2(0.5, 0.5)).rgb;
    f_color = vec4(c * 0.25, 1.0);
}
"""

FS_BLUR = """
#version 330
uniform sampler2D u_tex;
uniform vec2 u_dir;
in vec2 v_uv;
out vec4 f_color;
void main() {
    vec3 c = texture(u_tex, v_uv).rgb * 0.2270270;
    c += texture(u_tex, v_uv + u_dir * 1.3846154).rgb * 0.3162162;
    c += texture(u_tex, v_uv - u_dir * 1.3846154).rgb * 0.3162162;
    c += texture(u_tex, v_uv + u_dir * 3.2307692).rgb * 0.0702703;
    c += texture(u_tex, v_uv - u_dir * 3.2307692).rgb * 0.0702703;
    f_color = vec4(c, 1.0);
}
"""

FS_TONO = """
#version 330
uniform sampler2D u_tex;
uniform sampler2D u_b1;
uniform sampler2D u_b2;
uniform sampler2D u_b3;
uniform float u_bloom;
uniform float u_exposicion;
in vec2 v_uv;
out vec4 f_color;
vec3 tonos(vec3 x) {
    // curva filmica tipo ACES pero sin "toe": lineal hasta 0.55 (conserva las sombras del juego) y hombro
    // exponencial que satura los brillos hacia blanco (fuegos, fogonazos, sol)
    const float k = 0.55;
    vec3 h = k + (1.0 - k) * (1.0 - exp(-(x - k) / (1.0 - k)));
    vec3 y = mix(x, h, step(k, x));
    float l = dot(y, vec3(0.2126, 0.7152, 0.0722));
    float sat = smoothstep(0.75, 1.0, l);
    return mix(y, vec3(l), sat * 0.35);
}
void main() {
    vec3 c = texture(u_tex, v_uv).rgb;
    vec3 b = texture(u_b1, v_uv).rgb * 0.5 + texture(u_b2, v_uv).rgb * 0.8 + texture(u_b3, v_uv).rgb * 1.0;
    c += b * u_bloom;
    c = tonos(max(c * u_exposicion, 0.0));
    f_color = vec4(pow(c, vec3(1.0 / 2.2)), 1.0);
}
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
uniform float u_terror;
uniform float u_interferencia;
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
    if (u_interferencia > 0.0) {
        // la imagen se desgarra en franjas horizontales
        float h = hash(vec2(floor(v_uv.y * 70.0), floor(u_tiempo * 16.0)));
        if (h > 1.0 - 0.3 * u_interferencia)
            cz.x += (h - 0.5) * 0.12 * u_interferencia;
        cz.y += (hash(vec2(floor(u_tiempo * 9.0), 3.7)) - 0.5) * 0.01 * u_interferencia * u_interferencia;
    }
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
    if (u_terror > 0.0) {
        // terror: casi sin color, tono enfermizo, sombras aplastadas y vineta pesada
        float l2 = dot(col, vec3(0.299, 0.587, 0.114));
        col = mix(col, vec3(l2) * vec3(1.03, 1.0, 0.9), 0.6 * u_terror);
        col = mix(col, col * col * 1.35, 0.3 * u_terror);
        col *= mix(1.0, smoothstep(1.3, 0.2, r), 0.6 * u_terror);
        col += (hash(v_uv * u_res * 0.5 + fract(u_tiempo * 3.1) * 37.0) - 0.5) * 0.06 * u_terror;
    }
    if (u_interferencia > 0.0) {
        float lineas = 0.5 + 0.5 * sin(v_uv.y * u_res.y * 0.9 - u_tiempo * 40.0);
        float parpadeo = step(0.6, hash(vec2(floor(u_tiempo * 12.0), 9.1)));
        float s2 = hash(floor(v_uv * u_res / 3.0) + floor(u_tiempo * 50.0));
        col = mix(col, vec3(s2), 0.18 * u_interferencia * (0.4 + 0.6 * parpadeo));
        col *= 1.0 - 0.18 * u_interferencia * lineas;
    }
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


def malla_cajas(cajas, con_mallas=True):
    """Hornea una lista de cajas estaticas en un solo arreglo de vertices (pos, normal, color, emis).

    Con graficos detallados: las cajas con `malla` se sustituyen por su malla (unitaria escalada a la caja,
    o local colocada en `origen`), las `ocultas` no se dibujan y las paredes llevan oclusion en la base."""
    det = mallas.ACTIVO
    visibles = [c for c in cajas if not (det and getattr(c, "oculta", False))]
    simples = [c for c in visibles if not (det and getattr(c, "malla", 0))]
    partes = [_hornear_cubos(simples, det)]
    if det and con_mallas:
        grupos = {}
        for c in visibles:
            if getattr(c, "malla", 0):
                grupos.setdefault(c.malla, []).append(c)
        for t, grupo in grupos.items():
            partes.append(_hornear_malla(t, grupo))
    partes = [p for p in partes if len(p)]
    if not partes:
        return np.zeros((0, 11), dtype="f4")
    return np.concatenate(partes).astype("f4")


def _SIN_LOD_ESTATICO():
    """Mallas del escenario que se ven completas a cualquier distancia (siluetas: arboles, rocas, cactus)."""
    from .mallas_escenario import TIPOS
    return {t for n, t in TIPOS.items() if n.startswith(("copa", "pino", "palma", "hoja", "roca", "cactus", "nopal",
                                                         "tronco"))}


def instancias_cajas(cajas):
    """Cajas con malla detallada -> grupos (tipo, datos (n, 20)) para dibujarlas con instancing
    (una sola copia de cada malla en la GPU) en vez de hornearlas en la malla del nivel."""
    if not mallas.ACTIVO:
        return []
    from .vegetacion import datos_instancias
    quemado = mallas.mat_preset("quemado")
    grupos = {}
    for c in cajas:
        if getattr(c, "malla", 0) and not getattr(c, "oculta", False):
            grupos.setdefault(c.malla, []).append(c)
    out = []
    for t, grupo in grupos.items():
        col = np.array([c.color for c in grupo], dtype="f4")
        alfa = np.array([c.emis + (mallas.BASE_MAT * mallas.PRESETS["quemado"] if c.mat == quemado else 0.0)
                         for c in grupo], dtype="f4")
        yaw = np.array([c.yaw for c in grupo], dtype="f8")
        if grupo[0].origen is not None:
            P = np.array([c.origen for c in grupo], dtype="f8")
            uno = np.ones(len(grupo))
            d = datos_instancias(P[:, 0], P[:, 1], P[:, 2], yaw, uno, uno, uno, col, alfa)
        else:
            P = np.array([c.c for c in grupo], dtype="f8")
            Tm = np.array([c.t for c in grupo], dtype="f8")
            d = datos_instancias(P[:, 0], P[:, 1], P[:, 2], yaw, Tm[:, 0], Tm[:, 1], Tm[:, 2], col, alfa)
        out.append((t, d))
    return out


def _hornear_cubos(cajas, oclusion):
    if not cajas:
        return np.zeros((0, 11), dtype="f4")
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
    if oclusion:
        # base de muros y objetos altos mas oscura (oclusion/suciedad), sin costo de geometria
        ao = 0.24 * np.clip((tam[:, 1] - 0.3) / 1.2, 0.0, 1.0) * (emis < 0.5)
        abajo = (V[:, 1] < 0)[None, :]
        lado = (np.abs(N[:, 1]) < 0.5)[None, :]
        f = 1.0 - ao[:, None] * (abajo & lado)
        colores = colores * f[..., None]
    em = np.broadcast_to(emis[:, None, None], (n, 36, 1))
    mt = np.array([getattr(c, "mat", 0.0) or 0.0 for c in cajas], dtype="f4")
    mt = np.broadcast_to(mt[:, None, None], (n, 36, 1))
    return np.concatenate([pos, nor, colores, em, mt], axis=-1).reshape(-1, 11).astype("f4")


def _hornear_malla(t, cajas):
    d = mallas.datos(t)
    if len(d) == 0:
        return np.zeros((0, 11), dtype="f4")
    V, N, VC = d[:, :3], d[:, 3:6], d[:, 6:9]
    n, k = len(cajas), len(d)
    col = np.array([c.color for c in cajas], dtype="f4")
    emis = np.array([c.emis for c in cajas], dtype="f4")
    yaw = np.array([c.yaw for c in cajas], dtype="f4")
    local = cajas[0].origen is not None
    if local:
        C = np.array([c.origen for c in cajas], dtype="f4")
        loc = np.broadcast_to(V[None], (n, k, 3))
        nl = np.broadcast_to(N[None], (n, k, 3))
    else:
        C = np.array([c.c for c in cajas], dtype="f4")
        tam = np.maximum(np.array([c.t for c in cajas], dtype="f4"), 1e-4)
        loc = V[None, :, :] * tam[:, None, :]
        nl = N[None, :, :] / tam[:, None, :]
        nl = nl / np.maximum(np.linalg.norm(nl, axis=-1, keepdims=True), 1e-9)
    cy, sy = np.cos(yaw)[:, None], np.sin(yaw)[:, None]
    pos = np.stack([cy * loc[..., 0] + sy * loc[..., 2] + C[:, 0:1],
                    loc[..., 1] + C[:, 1:2],
                    -sy * loc[..., 0] + cy * loc[..., 2] + C[:, 2:3]], axis=-1)
    nor = np.stack([cy * nl[..., 0] + sy * nl[..., 2], nl[..., 1],
                    -sy * nl[..., 0] + cy * nl[..., 2]], axis=-1)
    colores = col[:, None, :] * VC[None, :, :]
    em = np.broadcast_to(emis[:, None, None], (n, k, 1))
    # material: el de la caja (si lo tiene) manda sobre el de los vertices de la malla
    mc = np.array([getattr(c, "mat", 0.0) or 0.0 for c in cajas], dtype="f4")[:, None]
    mt = np.where(mc > 0.5, mc, d[None, :, 9])[..., None]
    return np.concatenate([pos, nor, colores, em, mt], axis=-1).reshape(-1, 11).astype("f4")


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
        ee = np.zeros((k, 3, 2), dtype="f4")
        ee[..., 1] = mallas.mat(0.92, 0.0, "tierra")
        tris.append(np.concatenate([verts, nn, cc, ee], axis=-1).reshape(-1, 11))
    return np.concatenate(tris).astype("f4")


def _lin(c):
    """sRGB aproximado -> lineal (gamma 2.2)."""
    return np.power(np.maximum(np.asarray(c, dtype="f8"), 0.0), 2.2)


def _ortho_luz(sol_dir, centro, radio, prof, res):
    """Matriz ortografica (NDC) alineada con el sol, centrada en `centro` y ajustada a texeles."""
    f = np.asarray(sol_dir, dtype="f8")
    f = f / max(np.linalg.norm(f), 1e-6)
    arriba = np.array((0.0, 1.0, 0.0)) if abs(f[1]) < 0.99 else np.array((1.0, 0.0, 0.0))
    r = np.cross(f, arriba)
    r /= np.linalg.norm(r)
    u = np.cross(r, f)
    texel = 2.0 * radio / res
    cx = np.floor(np.dot(r, centro) / texel) * texel
    cy = np.floor(np.dot(u, centro) / texel) * texel
    cz = np.dot(f, centro)
    M = np.eye(4)
    M[0, :3], M[0, 3] = r / radio, -cx / radio
    M[1, :3], M[1, 3] = u / radio, -cy / radio
    M[2, :3], M[2, 3] = f / prof, -cz / prof
    return M


BIAS = np.array([[0.5, 0, 0, 0.5], [0, 0.5, 0, 0.5], [0, 0, 0.5, 0.5], [0, 0, 0, 1.0]])


class Renderizador:
    def __init__(self, ancho, alto):
        self.ancho, self.alto = ancho, alto
        self.ctx = ctx = moderngl.create_context()
        self.t0 = time.perf_counter()
        self.p_est = ctx.program(vertex_shader=VS_ESTATICO, fragment_shader=FS_MUNDO)
        self.p_caja = ctx.program(vertex_shader=VS_CAJAS, fragment_shader=FS_MUNDO)
        self.p_part = ctx.program(vertex_shader=VS_PART, fragment_shader=FS_MUNDO)
        self.p_post = ctx.program(vertex_shader=VS_QUAD, fragment_shader=FS_POST)
        self.p_hud = ctx.program(vertex_shader=VS_QUAD, fragment_shader=FS_HUD)
        self.p_s_est = ctx.program(vertex_shader=VS_SOMBRA_EST, fragment_shader=FS_VACIO)
        self.p_s_caja = ctx.program(vertex_shader=VS_SOMBRA_CAJA, fragment_shader=FS_VACIO)
        self.p_suelo = ctx.program(vertex_shader=VS_SUELO, fragment_shader=FS_SUELO)
        self.p_cielo = ctx.program(vertex_shader=VS_CIELO, fragment_shader=FS_CIELO)
        self.p_brillo = ctx.program(vertex_shader=VS_QUAD, fragment_shader=FS_BRILLO)
        self.p_bajar = ctx.program(vertex_shader=VS_QUAD, fragment_shader=FS_BAJAR)
        self.p_blur = ctx.program(vertex_shader=VS_QUAD, fragment_shader=FS_BLUR)
        self.p_tono = ctx.program(vertex_shader=VS_QUAD, fragment_shader=FS_TONO)
        self.mundo = (self.p_est, self.p_caja, self.p_part)

        self.vbo_cubo = ctx.buffer(CUBO.tobytes())
        cubo9 = np.concatenate([CUBO, np.ones((len(CUBO), 3), "f4"), np.zeros((len(CUBO), 1), "f4")], axis=1)
        self.vbo_cubo9 = ctx.buffer(np.ascontiguousarray(cubo9, dtype="f4").tobytes())
        self.tipos = {}          # tipo de malla -> recursos de GPU (ver _tipo)
        self.buf_cajas = ctx.buffer(reserve=80 * 4096, dynamic=True)
        self.buf_vm = ctx.buffer(reserve=80 * 256, dynamic=True)
        self.buf_part = ctx.buffer(reserve=44 * 8192, dynamic=True)
        self.buf_trans = ctx.buffer(reserve=44 * 4096, dynamic=True)
        cubo = (self.vbo_cubo, "3f 3f", "in_pos", "in_normal")
        cubo9 = (self.vbo_cubo9, "3f 3f 3f 1f", "in_pos", "in_normal", "in_vcol", "in_vmat")
        inst = (self.buf_cajas, "16f 4f/i", "in_model", "in_color")
        self.vao_cajas = ctx.vertex_array(self.p_caja, [cubo9, inst])
        self.vao_s_cajas = ctx.vertex_array(self.p_s_caja, [(self.vbo_cubo9, "3f 28x", "in_pos"), inst])
        self.vao_vm = ctx.vertex_array(self.p_caja, [cubo9, (self.buf_vm, "16f 4f/i", "in_model", "in_color")])
        self.tipos[0] = dict(n=36, buf=self.buf_cajas, vao=self.vao_cajas, vao_s=self.vao_s_cajas,
                             buf_vm=self.buf_vm, vao_vm=self.vao_vm)
        fmt_p = "3f 3f 4f 1f/i"
        attrs_p = ("in_offset", "in_scale", "in_color", "in_emis")
        self.vao_part = ctx.vertex_array(self.p_part, [cubo, (self.buf_part, fmt_p, *attrs_p)])
        self.vao_trans = ctx.vertex_array(self.p_part, [cubo, (self.buf_trans, fmt_p, *attrs_p)])

        quad = np.array([-1, -1, 0, 0, 1, -1, 1, 0, -1, 1, 0, 1, 1, 1, 1, 1], dtype="f4")
        self.vbo_quad = ctx.buffer(quad.tobytes())

        def vao_quad(p):
            return ctx.vertex_array(p, [(self.vbo_quad, "2f 2f", "in_vert", "in_uv")])

        self.vao_post = vao_quad(self.p_post)
        self.vao_hud = vao_quad(self.p_hud)
        self.vao_cielo = ctx.vertex_array(self.p_cielo, [(self.vbo_quad, "2f 8x", "in_vert")])
        self.vao_brillo = vao_quad(self.p_brillo)
        self.vao_bajar = vao_quad(self.p_bajar)
        self.vao_blur = vao_quad(self.p_blur)
        self.vao_tono = vao_quad(self.p_tono)

        def textura(tam, comp=4, dtype="f1"):
            t = ctx.texture(tam, comp, dtype=dtype)
            t.filter = (moderngl.LINEAR, moderngl.LINEAR)
            t.repeat_x = t.repeat_y = False
            return t

        # escena final LDR (la lee post)
        self.tex_escena = textura((ancho, alto))
        self.fbo = ctx.framebuffer(color_attachments=[self.tex_escena])
        # escena HDR
        self.tex_hdr = textura((ancho, alto), 4, "f2")
        self.fbo_hdr = ctx.framebuffer(color_attachments=[self.tex_hdr],
                                       depth_attachment=ctx.depth_renderbuffer((ancho, alto)))
        # cadena de bloom: 1/2, 1/4, 1/8
        self.bloom = []
        for div in (2, 4, 8):
            tam = (max(1, ancho // div), max(1, alto // div))
            a, b = textura(tam, 3, "f2"), textura(tam, 3, "f2")
            self.bloom.append((tam, a, ctx.framebuffer([a]), b, ctx.framebuffer([b])))
        # sombras
        self.tex_sombra = ctx.depth_texture((SOMBRA_RES, SOMBRA_RES))
        self.tex_sombra.filter = (moderngl.LINEAR, moderngl.LINEAR)
        self.tex_sombra.compare_func = "<="
        self.tex_sombra.repeat_x = self.tex_sombra.repeat_y = False
        self.fbo_sombra = ctx.framebuffer(depth_attachment=self.tex_sombra)
        # altura del suelo (para oclusion cerca del piso)
        self.tex_suelo = ctx.depth_texture((1, 1))
        self.tex_suelo.compare_func = ""
        self.suelo_par = (0.0, 0.0, 1.0, 1.0)
        self.suelo_y = (0.0, 1.0, 0.0)

        rng = np.random.default_rng(7)
        self.tex_ruido = ctx.texture((64, 64), 1, (rng.random((64, 64)) * 255).astype("u1").tobytes())
        self.tex_ruido.filter = (moderngl.LINEAR, moderngl.LINEAR)
        self.tex_hud = textura((ancho, alto))
        # normal maps por material (generados por codigo, ver relieve.py)
        capas = relieve_mod.generar()
        self.tex_relieve = ctx.texture_array((capas.shape[2], capas.shape[1], capas.shape[0]), 4,
                                             np.ascontiguousarray(capas).tobytes())
        self.tex_relieve.build_mipmaps()
        self.tex_relieve.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR)
        self.tex_relieve.anisotropy = 8.0
        self.vao_est = None
        self.vao_s_est = None
        self.vbo_est = None
        self.estaticos = []      # grupos instanciados del escenario (ver _cargar_instancias)
        self._cull = None

    # ------------------------------------------------------------------
    def cargar_malla(self, verts, instancias=None):
        if self.vao_est is not None:
            self.vao_est.release()
            self.vao_s_est.release()
            self.vbo_est.release()
        verts = np.ascontiguousarray(verts, dtype="f4")
        self.vbo_est = self.ctx.buffer(verts.tobytes())
        self.vao_est = self.ctx.vertex_array(
            self.p_est, [(self.vbo_est, "3f 3f 3f 1f 1f", "in_pos", "in_normal", "in_color", "in_emis", "in_mat")])
        # mismo VBO, solo posiciones para la pasada de sombras
        self.vao_s_est = self.ctx.vertex_array(self.p_s_est, [(self.vbo_est, "3f 32x", "in_pos")])
        self._hornear_suelo(verts)
        self._cargar_instancias(instancias or [])

    # ------------------------------------------------------------------ escenario instanciado
    def _geo(self, t):
        if t == 0:
            return (self.vbo_cubo9, "3f 3f 3f 1f", "in_pos", "in_normal", "in_vcol", "in_vmat"), self.vbo_cubo9
        r = self._tipo(t)
        return (r["vbo"], "3f 3f 3f 1f", "in_pos", "in_normal", "in_vcol", "in_vmat"), r["vbo"]

    def _variante(self, t, n):
        ctx = self.ctx
        geo, vbo = self._geo(t)
        buf = ctx.buffer(reserve=max(80 * n, 80), dynamic=True)
        inst = (buf, "16f 4f/i", "in_model", "in_color")
        return dict(t=t, buf=buf, n=0, vao=ctx.vertex_array(self.p_caja, [geo, inst]),
                    vao_s=ctx.vertex_array(self.p_s_caja, [(vbo, "3f 28x", "in_pos"), inst]))

    def _cargar_instancias(self, grupos):
        for g in self.estaticos:
            for v in g["var"]:
                v["vao"].release()
                v["vao_s"].release()
                v["buf"].release()
        self.estaticos = []
        self._cull = None
        from .mallas_escenario import VEGETACION
        veg = set(VEGETACION.values())
        for t, datos in grupos:
            if datos is None or not len(datos):
                continue
            datos = np.ascontiguousarray(datos, dtype="f4")
            v = mallas.datos(t)
            r_malla = float(np.sqrt((v[:, :3] ** 2).sum(axis=1)).max())
            esc = np.sqrt(np.maximum.reduce([(datos[:, 0:3] ** 2).sum(1), (datos[:, 4:7] ** 2).sum(1),
                                             (datos[:, 8:11] ** 2).sum(1)]))
            lod = mallas.LOD.get(t)
            if t in veg or lod is None or t in _SIN_LOD_ESTATICO():
                lod = None
            g = dict(t=t, datos=datos, pos=datos[:, 12:15].astype("f4"), radio=(r_malla * esc).astype("f4"),
                     veg=t in veg, lod=lod, var=[self._variante(t, len(datos))])
            if lod is not None:
                g["var"].append(self._variante(lod, len(datos)))
            self.estaticos.append(g)

    def _actualizar_estaticos(self, cam, alcance):
        """Recorte por distancia y nivel de detalle (solo se recalcula si la camara se movio)."""
        if not self.estaticos:
            return
        cam = np.asarray(cam, dtype="f4")
        clave = (alcance,)
        if self._cull is not None and self._cull[1] == clave and float(np.sum((self._cull[0] - cam) ** 2)) < 4.0:
            return
        self._cull = (cam.copy(), clave)
        for g in self.estaticos:
            d = np.sqrt(((g["pos"] - cam) ** 2).sum(axis=1)) - g["radio"]
            vis = d < (HIERBA_R if g["veg"] else alcance)
            if g["lod"] is None:
                partes = [vis]
            else:
                cerca = vis & (d < LOD_ESTATICO_D)
                partes = [cerca, vis & ~cerca]
            for v, m in zip(g["var"], partes):
                sel = g["datos"][m]
                v["n"] = self._subir(v["buf"], sel) if len(sel) else 0

    def _lotes_estaticos(self, vegetacion=False):
        return [(v["vao"], v["vao_s"], v["n"]) for g in self.estaticos if g["veg"] == vegetacion
                for v in g["var"] if v["n"]]

    def _hornear_suelo(self, verts):
        """Mapa de altura del piso visto desde abajo (la superficie horizontal mas baja por celda)."""
        ctx = self.ctx
        self.suelo_y = (0.0, 1.0, 0.0)
        if len(verts) < 3:
            return
        P = verts[:, :3]
        lo, hi = P.min(axis=0).astype("f8"), P.max(axis=0).astype("f8")
        sx, sz = max(hi[0] - lo[0], 1.0), max(hi[2] - lo[2], 1.0)
        y0, ry = lo[1] - 1.0, max(hi[1] - lo[1] + 2.0, 1.0)
        res = (SUELO_RES, SUELO_RES)
        tex = ctx.depth_texture(res)
        fbo = ctx.framebuffer(depth_attachment=tex)
        M = np.zeros((4, 4))
        M[0, 0], M[0, 3] = 2.0 / sx, -1.0 - 2.0 * lo[0] / sx
        M[1, 2], M[1, 3] = 2.0 / sz, -1.0 - 2.0 * lo[2] / sz
        M[2, 1], M[2, 3] = 2.0 / ry, -1.0 - 2.0 * y0 / ry
        M[3, 3] = 1.0
        vao = ctx.vertex_array(self.p_suelo, [(self.vbo_est, "3f 3f 20x", "in_pos", "in_normal")])
        fbo.use()
        fbo.clear(depth=1.0)
        ctx.enable(moderngl.DEPTH_TEST)
        ctx.disable(moderngl.CULL_FACE)
        self._matriz(self.p_suelo, "u_vp", M)
        vao.render(moderngl.TRIANGLES)
        vao.release()
        fbo.release()
        tex.compare_func = ""
        tex.filter = (moderngl.LINEAR, moderngl.LINEAR)
        tex.repeat_x = tex.repeat_y = False
        self.tex_suelo.release()
        self.tex_suelo = tex
        self.suelo_par = (float(lo[0]), float(lo[2]), float(1.0 / sx), float(1.0 / sz))
        self.suelo_y = (float(y0), float(ry), 1.0)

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
            u.write(np.ascontiguousarray(np.asarray(m).T, dtype="f4").tobytes())

    def _comunes(self, p, e, L):
        self._matriz(p, "u_vp", e["vp"])
        for nombre, valor in L.items():
            if not nombre.startswith("_"):
                self._u(p, nombre, valor)
        self._u(p, "u_luz_pos", e["luz_pos"])
        self._u(p, "u_luz_color", L["_luz_color"])

    def _subir(self, buf, datos):
        if datos is None or len(datos) == 0:
            return 0
        datos = np.ascontiguousarray(datos, dtype="f4")
        if datos.nbytes > buf.size:
            buf.orphan(datos.nbytes * 2)
        buf.write(datos.tobytes())
        return len(datos)

    def _instancias(self, buf, vao, datos):
        n = self._subir(buf, datos)
        if n:
            vao.render(moderngl.TRIANGLES, instances=n)

    def _pantalla(self, fbo, prog, vao, tex, **unis):
        fbo.use()
        tex.use(0)
        self._u(prog, "u_tex", 0)
        for k, v in unis.items():
            self._u(prog, "u_" + k, v)
        vao.render(moderngl.TRIANGLE_STRIP)

    def _tipo(self, t):
        """Recursos de una malla detallada: VBO propio + buffers de instancias (mundo y viewmodel)."""
        r = self.tipos.get(t)
        if r is None:
            ctx = self.ctx
            v = mallas.datos(t)
            vbo = ctx.buffer(v.tobytes())
            buf = ctx.buffer(reserve=80 * 64, dynamic=True)
            buf_vm = ctx.buffer(reserve=80 * 16, dynamic=True)
            geo = (vbo, "3f 3f 3f 1f", "in_pos", "in_normal", "in_vcol", "in_vmat")
            r = dict(n=len(v), vbo=vbo, buf=buf, buf_vm=buf_vm,
                     vao=ctx.vertex_array(self.p_caja, [geo, (buf, "16f 4f/i", "in_model", "in_color")]),
                     vao_s=ctx.vertex_array(self.p_s_caja, [(vbo, "3f 28x", "in_pos"),
                                                            (buf, "16f 4f/i", "in_model", "in_color")]),
                     vao_vm=ctx.vertex_array(self.p_caja, [geo, (buf_vm, "16f 4f/i", "in_model", "in_color")]))
            self.tipos[t] = r
        return r

    @staticmethod
    def _partir(datos, cam=None):
        """Separa las instancias por tipo de malla (codificado en el alfa: emisivo + BASE * tipo)."""
        if datos is None or len(datos) == 0:
            return []
        datos = np.asarray(datos, dtype="f4")
        a = datos[:, 19]
        if not (a >= mallas.BASE - 1e-3).any():
            return [(0, datos)]
        tk, emis = mallas.separar(a)
        datos = np.array(datos, dtype="f4")
        datos[:, 19] = emis
        if not mallas.ACTIVO:
            return [(0, datos)]
        if cam is not None and mallas.LOD:
            tab = mallas.tabla_lod()
            tk = np.minimum(tk, len(tab) - 1)
            d2 = ((datos[:, 12:15] - np.asarray(cam, dtype="f4")) ** 2).sum(axis=1)
            lejos = d2 > mallas.LOD_DIST ** 2
            tk = np.where(lejos, tab[tk], tk)
        orden = np.argsort(tk, kind="stable")
        tk = tk[orden]
        datos = datos[orden]
        cortes = np.flatnonzero(np.diff(tk)) + 1
        ini = np.concatenate([[0], cortes])
        fin = np.concatenate([cortes, [len(tk)]])
        return [(int(tk[a]), datos[a:b]) for a, b in zip(ini, fin)]

    def _subir_tipos(self, datos, vm=False, cam=None):
        """Sube las instancias de cada tipo a su buffer. Devuelve [(recursos, n)]."""
        lotes = []
        for t, d in self._partir(datos, cam):
            r = self._tipo(t)
            n = self._subir(r["buf_vm" if vm else "buf"], d)
            if n:
                lotes.append((r, n))
        return lotes

    def dibujar(self, e):
        ctx = self.ctx
        t3 = lambda v: tuple(float(x) for x in v)
        cielo = np.asarray(e["cielo"], dtype="f8")
        lum = float(np.dot(cielo, (0.299, 0.587, 0.114)))
        dia = float(np.clip((lum - 0.06) / 0.19, 0.0, 1.0))
        dia = dia * dia * (3 - 2 * dia)
        sol_dir = np.asarray(e["sol_dir"], dtype="f8")
        sol_dir = sol_dir / max(np.linalg.norm(sol_dir), 1e-6)
        sol_col = _lin(e["sol_color"])
        tiempo = float(e.get("tiempo", time.perf_counter() - self.t0))

        # --- sombras del sol ---
        elev = -sol_dir[1]
        fuerza = float(np.clip(elev / 0.08, 0.0, 1.0)) * (0.6 + 0.4 * dia)
        if not e.get("sombras", True) or float(np.max(sol_col)) < 0.004:
            fuerza = 0.0
        lotes = self._subir_tipos(e.get("cajas"), cam=e["cam_pos"])
        alcance = float(np.clip(3.6 / max(float(e["niebla_dens"]), 1e-4), 110.0, 450.0))
        self._actualizar_estaticos(e["cam_pos"], round(alcance / 10) * 10)
        est = self._lotes_estaticos()
        veg = self._lotes_estaticos(True)
        smat = np.eye(4)
        if fuerza > 0.0:
            cam = np.asarray(e["cam_pos"], dtype="f8")
            fr = np.asarray(e["cam_dir"], dtype="f8").copy()
            fr[1] = 0.0
            fr /= max(np.linalg.norm(fr), 1e-6)
            M = _ortho_luz(sol_dir, cam + fr * SOMBRA_RADIO * 0.45, SOMBRA_RADIO, SOMBRA_PROF, SOMBRA_RES)
            smat = BIAS @ M
            self.fbo_sombra.use()
            self.fbo_sombra.clear(depth=1.0)
            ctx.enable(moderngl.DEPTH_TEST)
            ctx.disable(moderngl.BLEND)
            ctx.disable(moderngl.CULL_FACE)
            ctx.polygon_offset = (1.6, 4.0)
            if self.vao_s_est is not None:
                self._matriz(self.p_s_est, "u_vp", M)
                self.vao_s_est.render(moderngl.TRIANGLES)
            if lotes or est:
                self._matriz(self.p_s_caja, "u_vp", M)
                for r, n in lotes:
                    r["vao_s"].render(moderngl.TRIANGLES, instances=n)
                for _, vao_s, n in est:
                    vao_s.render(moderngl.TRIANGLES, instances=n)
            ctx.polygon_offset = (0.0, 0.0)

        # --- escena HDR ---
        niebla = _lin(e["niebla_color"])
        L = {
            "u_cam_pos": t3(e["cam_pos"]), "u_cam_dir": t3(e["cam_dir"]), "u_sol_dir": t3(sol_dir),
            "u_sol_color": t3(sol_col), "u_ambiente": t3(_lin(e["ambiente"])),
            "u_niebla_color": t3(niebla), "u_cielo": t3(_lin(cielo)), "u_dia": dia,
            "u_niebla_dens": float(e["niebla_dens"]), "u_linterna": float(e["linterna"]),
            "u_nluces": int(e["nluces"]), "u_emis_k": float(e.get("emisivo", 3.2)),
            "u_niebla_mov": float(e.get("niebla_mov", 0.0)), "u_t": tiempo,
            "u_sombra": 3, "u_suelo": 4, "u_pbr": 1.0 if (PBR and e.get("pbr", True)) else 0.0,
            "u_nmap": 7, "u_relieve_on": 1.0 if RELIEVE else 0.0,
            "u_sombra_par": (1.0 / SOMBRA_RES, 1.0 + 1.2 * (1.0 - dia), fuerza, 0.06),
            "u_suelo_par": self.suelo_par,
            "u_suelo_y": (self.suelo_y[0], self.suelo_y[1], self.suelo_y[2] * float(e.get("oclusion", 1.0))),
            "_luz_color": _lin(e["luz_color"]).astype("f4"),
        }
        self.tex_sombra.use(3)
        self.tex_suelo.use(4)
        self.tex_relieve.use(7)
        self.fbo_hdr.use()
        self.fbo_hdr.clear(niebla[0], niebla[1], niebla[2], 1.0, depth=1.0)
        ctx.enable(moderngl.DEPTH_TEST)
        ctx.disable(moderngl.BLEND)
        ctx.disable(moderngl.CULL_FACE)
        # pre-pasada de profundidad: el sombreado caro solo corre en el fragmento visible
        self.fbo_hdr.color_mask = (False, False, False, False)
        if self.vao_s_est is not None:
            self._matriz(self.p_s_est, "u_vp", e["vp"])
            self.vao_s_est.render(moderngl.TRIANGLES)
        if lotes or est:
            self._matriz(self.p_s_caja, "u_vp", e["vp"])
            for r, n in lotes:
                r["vao_s"].render(moderngl.TRIANGLES, instances=n)
            for _, vao_s, n in est:
                vao_s.render(moderngl.TRIANGLES, instances=n)
        self.fbo_hdr.color_mask = (True, True, True, True)
        self.fbo_hdr.use()
        for p in self.mundo:
            self._comunes(p, e, L)
            self._matriz(p, "u_sombra_mat", smat)
        self._u(self.p_caja, "u_vm", 0.0)
        ctx.depth_func = "<="
        self.fbo_hdr.depth_mask = False
        if self.vao_est is not None:
            self.vao_est.render(moderngl.TRIANGLES)
        for r, n in lotes:
            r["vao"].render(moderngl.TRIANGLES, instances=n)
        for vao, _, n in est:
            vao.render(moderngl.TRIANGLES, instances=n)
        self.fbo_hdr.depth_mask = True
        ctx.depth_func = "<"
        if veg:
            # vegetacion menuda: sin sombra propia ni pre-pasada (escribe su profundidad aqui)
            self._u(self.p_caja, "u_ondear", 1.0)
            self._u(self.p_caja, "u_hierba_r", HIERBA_R)
            for vao, _, n in veg:
                vao.render(moderngl.TRIANGLES, instances=n)
            self._u(self.p_caja, "u_ondear", 0.0)
        self._instancias(self.buf_part, self.vao_part, e.get("opacas"))
        # cielo: solo donde no hay geometria (profundidad == 1)
        pc = self.p_cielo
        for k in ("u_cam_pos", "u_sol_dir", "u_sol_color", "u_niebla_color", "u_cielo", "u_dia", "u_niebla_mov",
                  "u_t", "u_linterna", "u_cam_dir"):
            self._u(pc, k, L[k])
        self._u(pc, "u_astros", float(e.get("astros", 1.0)))
        self._matriz(pc, "u_inv_vp", np.linalg.inv(np.asarray(e["vp"], dtype="f8")))
        self._u(pc, "u_tiempo", tiempo)
        self._u(pc, "u_nubes", float(e.get("nubes", 0.55)))
        self._u(pc, "u_ruido", 6)
        self.tex_ruido.use(6)
        ctx.depth_func = "<="
        self.fbo_hdr.depth_mask = False
        self.vao_cielo.render(moderngl.TRIANGLE_STRIP)
        ctx.depth_func = "<"
        tr = e.get("transparentes")
        if tr is not None and len(tr):
            ctx.enable(moderngl.BLEND)
            ctx.blend_func = moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA
            self._instancias(self.buf_trans, self.vao_trans, tr)
            ctx.disable(moderngl.BLEND)
        self.fbo_hdr.depth_mask = True
        vm = e.get("vm")
        if vm is not None and len(vm):
            self._matriz(self.p_caja, "u_vp", e["vp_vm"])
            self._u(self.p_caja, "u_vm", 1.0)
            for r, n in self._subir_tipos(vm, vm=True):
                r["vao_vm"].render(moderngl.TRIANGLES, instances=n)
            self._u(self.p_caja, "u_vm", 0.0)

        # --- bloom ---
        ctx.disable(moderngl.DEPTH_TEST)
        ctx.disable(moderngl.BLEND)
        fuente, ftam = self.tex_hdr, (self.ancho, self.alto)
        for i, (tam, a, fa, b, fb) in enumerate(self.bloom):
            texel = (1.0 / ftam[0], 1.0 / ftam[1])
            if i == 0:
                self._pantalla(fa, self.p_brillo, self.vao_brillo, fuente, texel=texel,
                               umbral=float(e.get("umbral_bloom", 1.0)))
            else:
                self._pantalla(fa, self.p_bajar, self.vao_bajar, fuente, texel=texel)
            self._pantalla(fb, self.p_blur, self.vao_blur, a, dir=(1.0 / tam[0], 0.0))
            self._pantalla(fa, self.p_blur, self.vao_blur, b, dir=(0.0, 1.0 / tam[1]))
            fuente, ftam = a, tam
        # --- mapeo de tonos -> tex_escena ---
        pt = self.p_tono
        for i, (_, a, _, _, _) in enumerate(self.bloom):
            a.use(5 + i)
            self._u(pt, "u_b%d" % (i + 1), 5 + i)
        self._pantalla(self.fbo, pt, self.vao_tono, self.tex_hdr,
                       bloom=float(e.get("bloom", 0.3)), exposicion=float(e.get("exposicion", 1.0)))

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
