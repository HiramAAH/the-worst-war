"""Renderizador low poly con ModernGL: todo son cajas con sombreado plano + filtro bodycam.

Tuberia por cuadro:
  1. sombras del sol: 4 cascadas (CSM) en un atlas 2x2, esferas estabilizadas y ajustadas a texel, recorte
     por celdas/instancias visto desde el sol, cascadas lejanas en turnos; PCSS al sombrear (o el mapa unico clasico)
  2. escena en HDR (RGBA16F): sombreado lineal, cielo procedural, particulas, viewmodel
  3. bloom fisico (cadena de 6 niveles 1/2..1/64: bajada de 13 muestras con promedio de Karis, subida con filtro
     tienda, mezcla que conserva energia + suciedad de lente) o el clasico (umbral + gauss en 1/2, 1/4, 1/8);
     despues mapeo de tonos -> tex_escena (LDR)
  4. post(): filtro bodycam sobre tex_escena (sin cambios de interfaz)
"""
import time

import moderngl
import numpy as np
import pygame

from . import mallas
from . import relieve as relieve_mod
from . import nubes as nubes_mod

SOMBRA_RES = 1536        # modo clasico: resolucion efectiva de la unica cascada
SOMBRA_RADIO = 75.0      # media extension (m) de la caja de sombras (clasico)
SOMBRA_PROF = 260.0      # media profundidad (m) a lo largo del sol (clasico)
CSM = True               # Sombras: cascadas (CSM) + PCSS / un solo mapa (la de siempre)
CSM_RES = 1536           # resolucion de cada cascada (el atlas es de 2x2 cascadas)
CSM_CORTES = (0.05, 9.0, 26.0, 72.0, 210.0)   # m: limites de las 4 cascadas a lo largo de la vista
CSM_PERIODO = (1, 2, 2, 4)                    # cada cuantos cuadros se re-dibuja cada cascada
CSM_DESFASE = (0, 0, 1, 2)                    # turnos alternos: a lo mas 3 cascadas por cuadro
CSM_VEG = 2              # la vegetacion menuda proyecta sombra en las primeras N cascadas
GI = True                # Iluminacion global: rebote del sol (RSM -> sondas) + oclusion del cielo / ambiente fijo
GI_N = (32, 5, 32)       # sondas en x, capas (siguen al suelo), sondas en z
GI_PASO = (2.5, 2.8)     # m entre sondas: horizontal, vertical
GI_RSM_RES = 256         # resolucion del mapa de sombras reflectivo
GI_RSM_R = 60.0          # m: media extension del RSM alrededor del volumen
GI_RADIO = 14.0          # m: radio de donde junta luz cada sonda
GI_K = 1.0               # intensidad del rebote
GI_PERIODO = 3           # cada cuantos cuadros se recalcula el rebote
TECHO_TEXEL = 0.5        # m por texel del mapa de alturas (oclusion del cielo)
SSR = True               # Reflejos en pantalla (vidrios, charcos, pintura, metal) / solo reflejo del cielo
PARTICULAS = True        # Particulas HD (sprites iluminados, brillo aditivo, ambiente) / cubos (va con efectos.HD)
AMB_POLVO = 900          # particulas de polvo flotando al sol (GPU)
AMB_LUCES = 160          # luciernagas de noche en mapas con vegetacion (GPU)
BLOOM = True             # Bloom fisico (6 niveles, sin umbral, suciedad de lente) / bloom clasico (umbral + gauss)
BLOOM_NIVELES = 6
BLOOM_FUERZA = 0.14      # fraccion de la imagen que se reparte como resplandor (con e["bloom"] = 0.3)
BLOOM_RODILLA = (0.12, 0.6, 2.5)   # aporte de lo oscuro y luminancias de la rodilla suave
BLOOM_RADIO = 1.0        # texels del nivel chico al subir (filtro tienda)
BLOOM_SUCIO = 1.0        # intensidad de la suciedad de lente (solo la ilumina el resplandor ancho)
SUELO_RES = 1024
PBR = True               # Iluminacion: PBR (Cook-Torrance) / Simple (la de siempre)
RELIEVE = True           # Normal maps (relieve por material) / superficies planas
INSTANCING = True        # Escenario con instancing (+ vegetacion menuda) / todo horneado en una malla
HIERBA_R = 55.0          # metros: hasta donde se dibuja la vegetacion menuda
LOD_ESTATICO_D = 65.0    # metros: utileria y vehiculos estaticos pasan a su version simple
NUBES_VOL = True         # Nubes volumetricas (raymarching) / nubes planas de siempre
NUBES_DIV = 2            # resolucion del paso de nubes: 1/NUBES_DIV de la pantalla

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

NUBES_GLSL = """
uniform sampler3D u_vol;
uniform sampler2D u_clima;
uniform float u_cobertura;    // 0 = cielo despejado .. 1 = nublado
uniform float u_nubes_vol;
uniform vec3 u_viento;        // m/s
const float N_BASE = 1500.0, N_TOPE = 3300.0, N_R = 40000.0;   // capa de nubes y radio del "planeta"

float remap(float v, float a, float b, float c, float d) { return c + (v - a) * (d - c) / (b - a); }

float clima(vec2 xz) {
    return texture(u_clima, xz / 23000.0).r * 0.65 + texture(u_clima, xz / 7000.0 + 0.37).r * 0.35;
}

// densidad 0..1 en el punto q (ya desplazado por el viento) a la altura relativa hf (0 base, 1 tope)
float densidad_nube(vec3 q, float hf, bool detalle) {
    float cl = clima(q.xz);
    float cob = clamp(u_cobertura * (0.05 + 1.05 * cl) * 0.95, 0.0, 1.0);
    vec4 n = texture(u_vol, q / 5600.0);
    float wf = n.g * 0.625 + n.b * 0.25 + n.a * 0.125;
    float forma = remap(n.r, wf - 1.0, 1.0, 0.0, 1.0);
    // cumulos: base plana, cima redondeada (mas altos donde el clima es mas nublado)
    float grad = smoothstep(0.0, 0.1, hf) * smoothstep(1.0, 0.25 + 0.55 * cl, hf);
    float d = clamp(remap(forma * grad, 1.0 - cob, 1.0, 0.0, 1.0), 0.0, 1.0) * cob;
    if (d <= 0.0 || !detalle) return d;
    vec4 m = texture(u_vol, q / 1150.0 + vec3(0.0, u_t * 0.004, 0.0));
    float det = m.g * 0.625 + m.b * 0.25 + m.a * 0.125;
    det = mix(det, 1.0 - det, clamp(hf * 5.0, 0.0, 1.0));      // abajo jirones, arriba coliflor
    return clamp(remap(d, det * 0.38, 1.0, 0.0, 1.0), 0.0, 1.0);
}

// transmitancia de la luz del sol a traves de las nubes que hay encima del punto p (sombras en el suelo)
float sombra_nubes(vec3 p) {
    vec3 l = -u_sol_dir;
    if (u_nubes_vol < 0.5 || u_cobertura <= 0.0 || l.y < 0.04) return 1.0;
    float alt = N_BASE + (N_TOPE - N_BASE) * 0.35;
    vec3 q = p + l * ((alt - p.y) / l.y) + u_viento * u_t;
    float d = densidad_nube(q, 0.35, false);
    return mix(1.0, exp(-d * 9.0), smoothstep(0.04, 0.2, l.y));
}
"""

SOMBREAR = """
// sombras del sol: atlas de 2x2 cascadas (CSM). Cada cascada: mundo -> uv de su cuadro [0,1] + profundidad
uniform sampler2DShadow u_sombra;   // comparacion con PCF bilineal por hardware
uniform sampler2D u_sombra_d;       // el mismo atlas sin comparar (busqueda de bloqueadores)
uniform mat4 u_csm[4];
uniform vec4 u_csm_par[4];   // texel (m), profundidad por metro, uv por metro, texel (uv del cuadro)
uniform int u_ncsm;
uniform vec4 u_sombra_par;   // -, suavidad, fuerza, pcss (1) / pcf fijo de 4 muestras (0)
uniform sampler2D u_suelo;
uniform vec4 u_suelo_par;    // x0, z0, 1/ancho, 1/largo
uniform vec3 u_suelo_y;      // ymin, rango, activo
uniform float u_emis_k;

const vec2 POISSON[12] = vec2[](
    vec2(-0.326, -0.406), vec2(-0.840, -0.074), vec2(-0.696, 0.457), vec2(-0.203, 0.621),
    vec2(0.962, -0.195), vec2(0.473, -0.480), vec2(0.519, 0.767), vec2(0.185, -0.893),
    vec2(0.507, 0.064), vec2(0.896, 0.412), vec2(-0.322, -0.933), vec2(-0.792, -0.598));

// del uv de un cuadro al atlas (sin salirse del cuadro: los vecinos son otras cascadas)
vec2 csm_uv(int i, vec2 uv, float tx) {
    vec2 o = vec2(float(i - 2 * (i / 2)), float(i / 2)) * 0.5;
    return o + clamp(uv, vec2(tx), vec2(1.0 - tx)) * 0.5;
}

float csm_cascada(int i, vec3 sp, vec2 rot, float tanv) {
    vec4 par = u_csm_par[i];
    float tx = par.w;
    mat2 R = mat2(rot.x, rot.y, -rot.y, rot.x);
    float sesgo = (0.015 + par.x * (0.5 + 1.2 * tanv)) * par.y;
    if (u_sombra_par.w < 0.5) {
        // clasico: 4 muestras fijas (equivale a ~4x4 texeles)
        float t = tx * u_sombra_par.y;
        float z = sp.z - sesgo;
        float s = texture(u_sombra, vec3(csm_uv(i, sp.xy + vec2(-0.8, -0.3) * t, tx), z))
                + texture(u_sombra, vec3(csm_uv(i, sp.xy + vec2(0.3, -0.8) * t, tx), z))
                + texture(u_sombra, vec3(csm_uv(i, sp.xy + vec2(0.8, 0.3) * t, tx), z))
                + texture(u_sombra, vec3(csm_uv(i, sp.xy + vec2(-0.3, 0.8) * t, tx), z));
        return s * 0.25;
    }
    // PCSS: 1) bloqueadores promedio en un radio de ~0.45 m
    float rb = max(0.45 * par.z, 2.5 * tx);
    float zb = 0.0, nb = 0.0;
    float zr = sp.z - sesgo - rb / par.z * tanv * par.y;
    for (int k = 0; k < 8; k++) {
        float d = texture(u_sombra_d, csm_uv(i, sp.xy + R * POISSON[k] * rb, tx)).r;
        if (d < zr) { zb += d; nb += 1.0; }
    }
    if (nb < 0.5) return 1.0;                      // nada encima: luz plena, sin filtrar
    // 2) penumbra segun la distancia al bloqueador (disco solar exagerado): nitida al contacto, suave lejos
    float dz = (sp.z - zb / nb) / par.y;
    float pen = clamp(dz * 0.016 * u_sombra_par.y, 0.025, 0.42);
    float r = max(pen * par.z, 1.3 * tx);
    // 3) PCF con disco de Poisson rotado por pixel; sesgo proporcional al radio en superficies inclinadas
    float z = sp.z - sesgo - r / par.z * min(tanv, 3.0) * par.y;
    float s = 0.0;
    for (int k = 0; k < 12; k++) {
        s += texture(u_sombra, vec3(csm_uv(i, sp.xy + R * POISSON[k] * r, tx), z));
    }
    return s / 12.0;
}

vec3 csm_pos(int i, vec3 p, vec3 n, float ndl) {
    return (u_csm[i] * vec4(p + n * (u_csm_par[i].x * (1.6 - ndl)), 1.0)).xyz;
}

float csm_dentro(vec3 sp) {
    vec2 e = min(sp.xy, 1.0 - sp.xy);
    return (sp.z >= 1.0 || sp.z <= 0.0) ? 0.0 : min(e.x, e.y);
}

float sombra_sol(vec3 p, vec3 n, float ndl) {
    if (u_sombra_par.z <= 0.0) return 1.0;
    // ruido de gradiente intercalado: rota el disco en cada pixel (el grano bodycam lo disimula)
    float a = 6.2831853 * fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715))));
    vec2 rot = vec2(cos(a), sin(a));
    float tanv = clamp(sqrt(max(1.0 - ndl * ndl, 0.0)) / max(ndl, 0.05), 0.0, 5.0);
    for (int i = 0; i < 4; i++) {
        if (i >= u_ncsm) break;
        vec3 sp = csm_pos(i, p, n, ndl);
        float e = csm_dentro(sp);
        if (e <= 0.012) continue;                   // la cascada mas fina que contenga el punto
        float s = csm_cascada(i, sp, rot, tanv);
        float borde = smoothstep(0.012, 0.09, e);
        if (borde < 1.0) {
            // franja de transicion: mezcla con la siguiente cascada (o se desvanece en la ultima)
            float s2 = 1.0;
            if (i + 1 < u_ncsm) {
                vec3 sp2 = csm_pos(i + 1, p, n, ndl);
                if (csm_dentro(sp2) > 0.012) s2 = csm_cascada(i + 1, sp2, rot, tanv);
            }
            s = mix(s2, s, borde);
        }
        return mix(1.0, s, u_sombra_par.z);
    }
    return 1.0;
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

// ---- iluminacion global ----
// 1) rebote del sol: rejilla de sondas pegada al suelo con irradiancia SH L1 (a + v.n por canal),
//    juntada de un mapa de sombras reflectivo (RSM) en otra pasada
// 2) oclusion del cielo: cuanto cielo ve el punto segun el mapa de alturas del escenario ("techo")
uniform float u_gi_on;
uniform float u_gi_rebote;   // peso del rebote (0 si no hay sol)
uniform sampler2D u_gi_r;
uniform sampler2D u_gi_g;
uniform sampler2D u_gi_b;
uniform vec4 u_gi_org;       // x0, z0, paso horizontal, paso vertical (las capas siguen al suelo)
uniform vec3 u_gi_n;         // sondas en x, capas, sondas en z
uniform sampler2D u_techo;
uniform vec4 u_techo_par;    // x0, z0, 1/ancho, 1/largo
uniform vec3 u_techo_y;      // ymin, rango, activo
const float GI_Y0 = 0.8;     // altura de la primera capa sobre el suelo

float altura_suelo(vec2 xz) {
    vec2 uv = (xz - u_suelo_par.xy) * u_suelo_par.zw;
    if (u_suelo_y.z <= 0.0 || uv.x < 0.0 || uv.y < 0.0 || uv.x > 1.0 || uv.y > 1.0) return 0.0;
    float d = texture(u_suelo, uv).r;
    return d > 0.9999 ? 0.0 : u_suelo_y.x + d * u_suelo_y.y;
}

float altura_techo(vec2 xz) {
    vec2 uv = clamp((xz - u_techo_par.xy) * u_techo_par.zw, 0.0, 1.0);
    return u_techo_y.x + (1.0 - texture(u_techo, uv).r) * u_techo_y.y;
}

// fraccion del cielo (ponderada por coseno) que ve el punto: horizonte en 5 direcciones + techo encima
float cielo_vis(vec3 p, vec3 n) {
    if (u_techo_y.z <= 0.0) return 1.0;
    vec3 q = p + n * 0.9;
    float arriba = 1.0 - smoothstep(0.2, 1.2, altura_techo(q.xz) - q.y);
    float suma = 0.0, peso = 0.0;
    for (int i = 0; i < 5; i++) {
        float ang = float(i) * 1.2566371 + 0.35;
        vec2 d = vec2(cos(ang), sin(ang));
        float el = 0.0;
        el = max(el, (altura_techo(q.xz + d * 2.2) - q.y) / 2.2);
        el = max(el, (altura_techo(q.xz + d * 7.5) - q.y) / 7.5);
        float s2 = el * el / (1.0 + el * el);           // sin^2 del angulo del horizonte
        float w = max(0.12, 0.5 + 0.5 * dot(n.xz, d) * (1.0 - abs(n.y)));
        suma += (1.0 - s2) * w;
        peso += w;
    }
    return min(suma / peso, mix(0.14, 1.0, arriba));
}

// irradiancia del rebote para la normal n (y hacia abajo, para el color de los reflejos); w = cobertura
vec3 gi_rebote(vec3 p, vec3 n, out vec3 abajo, out float w) {
    vec3 q = p + n * 0.4;
    vec2 g = (q.xz - u_gi_org.xy) / u_gi_org.z;
    float fy = (q.y - altura_suelo(q.xz) - GI_Y0) / u_gi_org.w;
    float e = min(min(g.x, g.y), min(u_gi_n.x - 1.0 - g.x, u_gi_n.z - 1.0 - g.y));
    w = smoothstep(0.0, 4.0, e) * (1.0 - smoothstep(u_gi_n.y - 1.5, u_gi_n.y - 0.5, fy));
    abajo = vec3(0.0);
    if (w <= 0.0) return vec3(0.0);
    fy = clamp(fy, 0.0, u_gi_n.y - 1.0);
    float l0 = floor(fy);
    float l1 = min(l0 + 1.0, u_gi_n.y - 1.0);
    float t = fy - l0;
    float u = (clamp(g.x, 0.0, u_gi_n.x - 1.0) + 0.5) / u_gi_n.x;
    float gz = clamp(g.y, 0.0, u_gi_n.z - 1.0) + 0.5;
    float H = u_gi_n.y * u_gi_n.z;
    vec2 uv0 = vec2(u, (l0 * u_gi_n.z + gz) / H);
    vec2 uv1 = vec2(u, (l1 * u_gi_n.z + gz) / H);
    vec4 R = mix(texture(u_gi_r, uv0), texture(u_gi_r, uv1), t);
    vec4 G = mix(texture(u_gi_g, uv0), texture(u_gi_g, uv1), t);
    vec4 B = mix(texture(u_gi_b, uv0), texture(u_gi_b, uv1), t);
    vec3 a = vec3(R.x, G.x, B.x) * 0.25;
    abajo = max(a - 0.5 * vec3(R.z, G.z, B.z), 0.0);
    return max(a + 0.5 * vec3(dot(R.yzw, n), dot(G.yzw, n), dot(B.yzw, n)), 0.0);
}

// ambiente difuso para la normal n: cielo (con su oclusion) + rebote (real con GI, falso sin ella)
vec3 ambiente(vec3 p, vec3 n, out vec3 suelo, out float vis) {
    vec3 l = -u_sol_dir;
    vec3 base = u_ambiente * vec3(0.36, 0.33, 0.30);
    vec3 falso = u_sol_color * 0.05 * max(l.y, 0.0);
    float h = n.y * 0.5 + 0.5;
    vis = 1.0;
    if (u_gi_on < 0.5) {
        suelo = base + falso;
        return mix(suelo, u_ambiente, h);
    }
    vis = cielo_vis(p, n);
    float w;
    vec3 abajo;
    vec3 E = gi_rebote(p, n, abajo, w) * u_gi_rebote;
    w *= step(0.001, u_gi_rebote);
    suelo = base * mix(0.55, 1.0, vis) + mix(falso, abajo, w);
    return mix(base * mix(0.55, 1.0, vis), u_ambiente * vis, h) + mix(falso * (1.0 - h), E, w);
}

uniform float u_pbr;

const float PI = 3.14159265;

// lo que sombrear_pbr deja para los reflejos en pantalla (SSR): peso especular y reflejo de entorno aplicado
vec3 g_peso = vec3(0.0);
vec3 g_env = vec3(0.0);
float g_rug = 1.0;
vec3 g_n = vec3(0.0, 1.0, 0.0);
float g_niebla = 0.0;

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
    // ambiente: difuso hemisferico (con iluminacion global) + reflejo del entorno con la integral analitica
    vec3 suelo;
    float vis;
    vec3 amb = ambiente(p, n, suelo, vis);
    vec2 ab = env_brdf(rug, ndv);
    vec3 fa = f0 * ab.x + ab.y;
    vec3 c = alb * amb * ao * (1.0 - fa);
    float ndl = dot(n, l);
    float sh = 1.0;
    if (ndl > 0.0) {
        sh = sombra_sol(p, n, ndl) * sombra_nubes(p);
        vec3 sol = u_sol_color * sh * mix(0.85, 1.0, ao);
        vec3 ks = especular(n, v, l, ndl, ndv, a, f0);
        float fd = 1.0 - pow(1.0 - ndl, 5.0) * 0.04;
        c += (alb * fd + PI * ks) * sol * ndl;
    } else if (u_sombra_par.z > 0.0) {
        sh = 0.0;
    }
    vec3 r = reflect(-v, n);
    float occ_esp = ao * mix(0.4, 1.0, sh) * mix(0.3, 1.0, vis) * smoothstep(-0.35, 0.15, dot(r, n) + 0.15);
    g_peso = fa * occ_esp;
    g_env = entorno(r, rug, suelo) * g_peso;
    g_rug = rug;
    g_n = n;
    c += g_env;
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
    c = niebla(c, p, v, dist, emis);
    float k = (1.0 - g_niebla) * (1.0 - emis);      // lo que queda del reflejo tras la niebla
    g_peso *= k;
    g_env *= k;
    return c;
}

vec3 sombrear_simple(vec3 base, vec3 n, vec3 p, vec3 v, float dist) {
    vec3 l = -u_sol_dir;
    float ao = oclusion(p, n);
    // ambiente hemisferico: cielo arriba, rebote del suelo abajo (real con iluminacion global)
    vec3 suelo;
    float vis;
    vec3 luz = ambiente(p, n, suelo, vis) * ao;
    float ndl = dot(n, l);
    vec3 spec = vec3(0.0);
    if (ndl > 0.0) {
        float sh = sombra_sol(p, n, ndl) * sombra_nubes(p);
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
    g_niebla = f * (1.0 - 0.6 * emis);
    return mix(c, nieb, g_niebla);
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
layout(location = 0) out vec4 f_color;
layout(location = 1) out vec4 f_ssr;    // normal (octaedro), rugosidad, peso especular
layout(location = 2) out vec4 f_env;    // reflejo de entorno ya sumado (el SSR lo reemplaza donde acierta)
uniform float u_ssr_on;
uniform float u_mojado;                 // lluvia: piso mojado con charcos
""" + COMUN + NUBES_GLSL + SOMBREAR + RELIEVE_GLSL + """
// ruido de valor suave (charcos con orillas redondeadas)
float hash2(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float ruido2(vec2 p) {
    vec2 i = floor(p), f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    return mix(mix(hash2(i), hash2(i + vec2(1.0, 0.0)), f.x), mix(hash2(i + vec2(0.0, 1.0)), hash2(i + 1.0), f.x), f.y);
}

vec2 oct(vec3 n) {
    n /= abs(n.x) + abs(n.y) + abs(n.z);
    vec2 o = n.xz;
    if (n.y < 0.0) o = (1.0 - abs(o.yx)) * vec2(o.x >= 0.0 ? 1.0 : -1.0, o.y >= 0.0 ? 1.0 : -1.0);
    return o;
}

void main() {
    vec3 col = v_color.rgb;
    vec3 n = normalize(v_normal);
    if (u_relieve_on > 0.5 && v_mat.z > 0.5) n = relieve(n, col);
    vec2 rm = v_mat.xy;
    if (u_mojado > 0.0 && v_normal.y > 0.7 && v_emis < 0.5 && (u_techo_y.z <= 0.0 || altura_techo(v_pos.xz) < v_pos.y + 0.4)) {
        // a la intemperie y mirando al cielo: mojado; los charcos (ruido grande) casi espejo
        float r = ruido2(v_pos.xz * 0.16) * 0.62 + ruido2(v_pos.xz * 0.47 + 7.3) * 0.28
                + ruido2(v_pos.xz * 1.9 + 2.1) * 0.10;
        float charco = smoothstep(0.6, 0.66, r) * u_mojado;
        float moj = u_mojado * (1.0 - rm.y);
        col *= mix(1.0, 0.62, moj);
        rm.x = mix(rm.x, mix(min(rm.x, 0.38), 0.03, charco), moj);
        n = normalize(mix(n, normalize(v_normal), charco));
    }
    f_color = vec4(sombrear(col, n, v_pos, v_emis, rm), v_color.a);
    float m = u_ssr_on * u_pbr * smoothstep(0.5, 0.28, g_rug);
    f_ssr = vec4(oct(g_n), g_rug, dot(g_peso, vec3(0.3333)) * m);
    f_env = vec4(g_env * m, 0.0);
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

# --- particulas HD: sprites orientados a la camara ---
# u_tipo: 0 = humo/polvo/gas/lluvia (iluminado, mezcla alfa), 1 = fuego/chispas (luz aditiva), 2 = ambiente
SPRITE_VARYINGS = """
out vec2 v_uv;
out vec4 v_color;
out vec3 v_pos;
out float v_w;
out float v_vida;
out float v_semilla;
out float v_estela;
out float v_tam;
out float v_emis;
out vec3 v_der;
out vec3 v_arr;
"""

VS_SPRITE = """
#version 330
uniform mat4 u_vp;
uniform vec3 u_cam_pos;
uniform float u_tipo;
uniform float u_t;
in vec2 in_vert;
in vec3 in_offset;
in vec3 in_scale;
in vec4 in_color;
in float in_emis;
in vec3 in_vel;
in float in_semilla;
in float in_vida;
""" + SPRITE_VARYINGS + """
void main() {
    vec3 c = in_offset;
    vec3 cam = u_cam_pos - c;
    float dist = max(length(cam), 1e-3);
    cam /= dist;
    float s = in_scale.x;
    // velocidad en el plano de la pantalla: chispas y gotas se estiran (desenfoque de movimiento)
    vec3 vp = in_vel - cam * dot(in_vel, cam);
    float lp = length(vp);
    float largo = lp * (u_tipo > 0.5 ? 0.04 : 0.03);
    bool estela = lp > 0.5 && largo > s * 1.2 && (u_tipo > 0.5 || s < 0.06);
    vec3 der, arr;
    float rx, ry;
    if (estela) {
        arr = vp / lp;
        der = normalize(cross(arr, cam));
        rx = s * 0.55;
        ry = largo * 0.5 + s * 0.5;
        c -= arr * largo * 0.45;                 // la estela queda detras
    } else {
        vec3 up0 = abs(cam.y) < 0.99 ? vec3(0.0, 1.0, 0.0) : vec3(1.0, 0.0, 0.0);
        der = normalize(cross(up0, cam));
        arr = cross(cam, der);
        float a = in_semilla * 6.2831853 + u_t * (in_semilla - 0.5) * 0.7;
        vec3 d2 = der * cos(a) + arr * sin(a);
        arr = arr * cos(a) - der * sin(a);
        der = d2;
        rx = ry = s * (u_tipo > 0.5 ? 0.95 : 0.8);
    }
    rx = max(rx, dist * 0.0011);                 // al menos ~1 pixel de ancho
    vec3 p = c + der * in_vert.x * rx + arr * in_vert.y * ry;
    v_uv = in_vert;
    v_color = in_color;
    v_pos = p;
    v_vida = in_vida;
    v_semilla = in_semilla;
    v_estela = estela ? 1.0 : 0.0;
    v_tam = max(rx, ry);
    v_emis = in_emis;
    v_der = der;
    v_arr = arr;
    gl_Position = u_vp * vec4(p, 1.0);
    v_w = gl_Position.w;
}
"""

# particulas del ambiente generadas en la GPU (sin CPU): polvo al sol de dia, luciernagas de noche
VS_AMBIENTE = """
#version 330
uniform mat4 u_vp;
uniform vec3 u_cam_pos;
uniform float u_t;
uniform float u_amb_tipo;    // 1 polvo, 2 luciernagas
uniform vec3 u_caja;         // tamano de la caja que envuelve a la camara
in vec2 in_vert;
in vec4 in_semilla;
""" + SPRITE_VARYINGS + """
void main() {
    vec3 sm = in_semilla.xyz;
    vec3 deriva = u_amb_tipo < 1.5
        ? vec3(0.25, 0.04, 0.12) * u_t + 0.35 * vec3(sin(u_t * 0.31 + sm.x * 40.0), sin(u_t * 0.23 + sm.y * 30.0), cos(u_t * 0.27 + sm.z * 50.0))
        : 1.1 * vec3(sin(u_t * 0.5 + sm.x * 60.0), 0.4 * sin(u_t * 0.7 + sm.y * 50.0), cos(u_t * 0.45 + sm.z * 70.0));
    vec3 p = sm * u_caja + deriva;
    // envolver alrededor de la camara
    p = u_cam_pos + mod(p - u_cam_pos + u_caja * 0.5, u_caja) - u_caja * 0.5;
    if (u_amb_tipo > 1.5) p.y = u_cam_pos.y - 1.3 + fract(sm.y * 7.3) * 2.6 + 0.3 * sin(u_t * 0.8 + sm.x * 20.0);
    vec3 cam = u_cam_pos - p;
    float dist = max(length(cam), 1e-3);
    cam /= dist;
    vec3 up0 = abs(cam.y) < 0.99 ? vec3(0.0, 1.0, 0.0) : vec3(1.0, 0.0, 0.0);
    vec3 der = normalize(cross(up0, cam));
    vec3 arr = cross(cam, der);
    float s = u_amb_tipo < 1.5 ? 0.006 + 0.008 * in_semilla.w : 0.035;
    s = max(s, dist * 0.0012);
    // se desvanecen hacia el borde de la caja
    vec3 e = abs(p - u_cam_pos) / (u_caja * 0.5);
    float borde = 1.0 - smoothstep(0.7, 1.0, max(max(e.x, e.y), e.z));
    float parpadeo = u_amb_tipo < 1.5 ? 1.0
        : smoothstep(0.55, 1.0, sin(u_t * (0.9 + in_semilla.w) + sm.x * 40.0) * 0.5 + 0.5);
    p += (der * in_vert.x + arr * in_vert.y) * s * 2.5;
    v_uv = in_vert;
    v_color = vec4(u_amb_tipo < 1.5 ? vec3(1.0, 0.95, 0.85) : vec3(0.75, 1.0, 0.3), borde * parpadeo);
    v_pos = p;
    v_vida = 1.0;
    v_semilla = in_semilla.w;
    v_estela = 0.0;
    v_tam = s;
    v_emis = 1.0;
    v_der = der;
    v_arr = arr;
    gl_Position = u_vp * vec4(p, 1.0);
    v_w = gl_Position.w;
}
"""

FS_SPRITE = """
#version 330
in vec2 v_uv;
in vec4 v_color;
in vec3 v_pos;
in float v_w;
in float v_vida;
in float v_semilla;
in float v_estela;
in float v_tam;
in float v_emis;
in vec3 v_der;
in vec3 v_arr;
uniform float u_tipo;
uniform sampler2D u_prof;
uniform mat4 u_inv_vp;
uniform vec2 u_res;
uniform float u_emis_k;
uniform float u_amb_tipo;
out vec4 f_color;
""" + COMUN + """
float hash2(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float ruido2(vec2 p) {
    vec2 i = floor(p), f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    return mix(mix(hash2(i), hash2(i + vec2(1.0, 0.0)), f.x), mix(hash2(i + vec2(0.0, 1.0)), hash2(i + 1.0), f.x), f.y);
}

void main() {
    float d = length(v_uv);
    if (d > 1.0) discard;
    // prueba de profundidad a mano + particula "suave": se desvanece al tocar la geometria
    vec2 suv = gl_FragCoord.xy / u_res;
    float ds = texture(u_prof, suv).r;
    float ws = 1e6;
    if (ds < 1.0) ws = 1.0 / dot(vec4(u_inv_vp[0][3], u_inv_vp[1][3], u_inv_vp[2][3], u_inv_vp[3][3]),
                                 vec4(suv * 2.0 - 1.0, ds * 2.0 - 1.0, 1.0));
    float dz = ws - v_w;
    if (dz <= 0.0) discard;
    float suave = clamp(dz / max(v_tam * 0.8, 0.04), 0.0, 1.0) * clamp((v_w - 0.12) / 0.5, 0.0, 1.0);
    vec3 v = u_cam_pos - v_pos;
    float dist = max(length(v), 1e-3);
    v /= dist;
    float f = 1.0 - exp(-pow(dist * u_niebla_dens, 1.4));
    f = pow(clamp(f, 0.0, 1.0), 1.7);
    vec3 base = pow(max(v_color.rgb, vec3(0.0)), vec3(2.2));
    if (u_tipo > 1.5) {
        // polvo / luciernaga: punto suave; el polvo solo se ve a contraluz del sol
        float core = exp(-d * d * 5.0);
        vec3 c;
        if (u_amb_tipo > 1.5) c = base * 5.0;
        else c = u_sol_color * (0.02 + 0.5 * pow(max(dot(-v, -u_sol_dir), 0.0), 12.0)) * mix(0.4, 1.0, u_dia);
        f_color = vec4(c * core * v_color.a * suave * (1.0 - f), 0.0);
        return;
    }
    if (u_tipo > 0.5) {
        // fuego / chispas: luz aditiva, nucleo blanco que se enfria a naranja y rojo con la edad
        float core = exp(-d * d * 6.0);
        float halo = (1.0 - d) * (1.0 - d);
        float n = ruido2(v_uv * 2.3 + v_semilla * 13.0 + vec2(0.0, -u_t * 3.0));
        float a = v_estela > 0.5 ? (1.0 - v_uv.x * v_uv.x) * smoothstep(1.0, 0.4, abs(v_uv.y)) * 1.4
                                 : (core * 1.3 + halo * mix(0.45, 1.15, n));
        float calor = smoothstep(0.05, 0.75, v_vida);
        vec3 c = mix(base * vec3(1.0, 0.45, 0.25) * 0.55, mix(base, vec3(1.0, 0.93, 0.78), 0.45), calor);
        c += vec3(1.0, 0.95, 0.85) * core * calor * 0.8;
        f_color = vec4(c * u_emis_k * a * suave * (1.0 - 0.75 * f), 0.0);
        return;
    }
    // humo / polvo / gas: esfera difusa con ruido animado, iluminada
    float a;
    if (v_estela > 0.5) {
        a = (1.0 - v_uv.x * v_uv.x) * smoothstep(1.0, 0.5, abs(v_uv.y));          // gota de lluvia
    } else {
        float n = ruido2(v_uv * 1.7 + v_semilla * 31.0 + vec2(0.0, u_t * 0.25)) * 0.6
                + ruido2(v_uv * 3.9 - v_semilla * 17.0 + u_t * 0.4) * 0.4;
        a = smoothstep(1.0, 0.2, d) * mix(0.3, 1.3, n);
    }
    a *= v_color.a * suave;
    if (a < 0.002) discard;
    vec3 n3 = normalize(v_der * v_uv.x + v_arr * v_uv.y + v * sqrt(max(1.0 - d * d, 0.0)));
    vec3 l = -u_sol_dir;
    float frente = pow(max(dot(-v, l), 0.0), 6.0);                          // contraluz: borde plateado
    vec3 luz = u_ambiente * (0.75 + 0.25 * n3.y)
             + u_sol_color * (0.25 + 0.6 * clamp(dot(n3, l) * 0.5 + 0.5, 0.0, 1.0) + 1.2 * frente) * 0.8;
    for (int i = 0; i < 8; i++) {
        if (i >= u_nluces) break;
        vec3 dl = u_luz_pos[i].xyz - v_pos;
        float at = clamp(1.0 - length(dl) / u_luz_pos[i].w, 0.0, 1.0);
        luz += u_luz_color[i] * at * at * 0.9;
    }
    if (u_linterna > 0.0) {
        // el haz de la linterna se ve en el humo
        float cd = dot(-v, u_cam_dir);
        luz += vec3(1.0, 0.92, 0.75) * u_linterna * (smoothstep(0.86, 0.975, cd) * 3.6 + smoothstep(0.7, 0.88, cd) * 0.35)
             / (1.0 + 0.007 * dist * dist);
    }
    vec3 c = base * luz + base * v_emis * u_emis_k;
    c = mix(c, cielo_base(-v), f);
    f_color = vec4(c * a, a);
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
uniform float u_ondear;      // vegetacion: mismo vaiven y encogimiento que en VS_CAJAS
uniform float u_t;
uniform vec3 u_cam_pos;
uniform float u_hierba_r;
invariant gl_Position;
in vec3 in_pos;
in mat4 in_model;
in vec4 in_color;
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
    gl_Position = u_vp * w;
    float emis = in_color.a - 10.0 * floor(in_color.a / 10.0 + 1e-4);
    if (emis > 0.5) gl_Position = vec4(0.0, 0.0, -2.0, 1.0);  // trazadoras / emisivos no proyectan
}
"""

FS_VACIO = """
#version 330
void main() {}
"""

# --- reflejos en pantalla (SSR) ---
# por pixel brillante: rayo reflejado en el mundo, proyectado a pantalla y comparado con la profundidad de la
# escena; donde acierta, cambia el reflejo del entorno (cielo) por lo que de verdad se ve ahi
FS_SSR = """
#version 330
in vec2 v_uv;
uniform sampler2D u_prof;
uniform sampler2D u_gssr;
uniform sampler2D u_genv;
uniform sampler2D u_color;   // copia de la escena con mipmaps (reflejos rugosos = mas borrosos)
uniform mat4 u_vp;
uniform mat4 u_inv_vp;
uniform vec3 u_cam_pos;
uniform vec2 u_res;
uniform float u_mips;
out vec4 f_color;

vec3 desoct(vec2 o) {
    vec3 n = vec3(o.x, 1.0 - abs(o.x) - abs(o.y), o.y);
    if (n.y < 0.0) n.xz = (1.0 - abs(n.zx)) * vec2(n.x >= 0.0 ? 1.0 : -1.0, n.z >= 0.0 ? 1.0 : -1.0);
    return normalize(n);
}

vec3 mundo(vec2 uv, float d) {
    vec4 h = u_inv_vp * vec4(uv * 2.0 - 1.0, d * 2.0 - 1.0, 1.0);
    return h.xyz / h.w;
}

void main() {
    vec4 g = texture(u_gssr, v_uv);
    if (g.w < 0.004) discard;
    float d0 = texture(u_prof, v_uv).r;
    if (d0 >= 1.0) discard;
    vec3 p = mundo(v_uv, d0);
    vec3 n = desoct(g.xy);
    float rug = g.z;
    vec3 v = p - u_cam_pos;
    float dist = length(v);
    v /= dist;
    vec3 r = reflect(v, n);
    float cara = smoothstep(-0.05, 0.25, dot(r, v));          // rayos hacia la camara: no hay informacion
    if (cara <= 0.0) discard;
    p += n * (0.02 + dist * 0.002);
    // marcha con paso creciente + refinado binario
    float ruido = fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715))));
    float paso = max(0.12, dist * 0.025);
    float t = paso * (0.5 + ruido);
    float t0 = 0.0;
    float acierto = 0.0;
    vec2 uv = v_uv;
    for (int i = 0; i < 28; i++) {
        vec3 q = p + r * t;
        vec4 c = u_vp * vec4(q, 1.0);
        if (c.w <= 0.05) break;
        uv = c.xy / c.w * 0.5 + 0.5;
        if (uv.x < 0.0 || uv.y < 0.0 || uv.x > 1.0 || uv.y > 1.0) break;
        float ds = texture(u_prof, uv).r;
        if (ds < 1.0) {
            float ws = (u_vp * vec4(mundo(uv, ds), 1.0)).w;
            float dz = c.w - ws;
            if (dz > 0.0 && dz < max(0.35, paso * 2.5)) {
                // refinar entre el paso anterior y este
                float a = t0, b = t;
                for (int k = 0; k < 5; k++) {
                    float m = 0.5 * (a + b);
                    vec4 cm = u_vp * vec4(p + r * m, 1.0);
                    vec2 um = cm.xy / cm.w * 0.5 + 0.5;
                    float dm = texture(u_prof, um).r;
                    float wm = (u_vp * vec4(mundo(um, dm), 1.0)).w;
                    if (cm.w > wm) { b = m; uv = um; } else { a = m; }
                }
                t = b;
                acierto = 1.0;
                break;
            }
        }
        t0 = t;
        t += paso;
        paso *= 1.16;
    }
    if (acierto < 0.5) discard;
    // la superficie golpeada debe mirar hacia el rayo (si no, es su reverso: no confiar)
    vec4 gh = texture(u_gssr, uv);
    vec2 borde = smoothstep(vec2(0.0), vec2(0.08), uv) * smoothstep(vec2(0.0), vec2(0.08), 1.0 - uv);
    float conf = cara * borde.x * borde.y * (1.0 - smoothstep(60.0, 110.0, t));
    if (gh.w > 0.0 || gh.x != 0.0 || gh.y != 0.0) conf *= smoothstep(0.15, -0.1, dot(desoct(gh.xy), r));
    // rugosidad: mas lejos el impacto, mas abierto el cono -> mipmap mas borroso
    float cono = rug * rug * t * 2.0 / max(dist + t, 1.0);
    float lod = clamp(log2(max(cono * u_res.y * 0.5, 1.0)), 0.0, u_mips);
    vec3 col = textureLod(u_color, uv, lod).rgb;
    vec3 env = texture(u_genv, v_uv).rgb;
    f_color = vec4((col * g.w - env) * conf, 0.0);
}
"""

# el trazado va a media resolucion; aqui se suma a resolucion completa solo sobre pixeles brillantes
FS_SSR_MEZCLA = """
#version 330
in vec2 v_uv;
uniform sampler2D u_ssr;
uniform sampler2D u_gssr;
out vec4 f_color;
void main() {
    if (texture(u_gssr, v_uv).w < 0.004) discard;
    f_color = vec4(texture(u_ssr, v_uv).rgb, 0.0);
}
"""

# --- iluminacion global ---
# mapa de sombras reflectivo: lo que ve el sol, con el flujo que rebota (albedo * sol por m2 del plano de la luz)
FS_RSM = """
#version 330
in vec3 v_pos;
in vec3 v_normal;
in vec4 v_color;
in float v_emis;
in vec3 v_mat;
uniform vec3 u_sol_dir;
uniform vec3 u_sol_color;
layout(location = 0) out vec4 o_flujo;
layout(location = 1) out vec4 o_normal;
void main() {
    vec3 n = normalize(v_normal);
    if (dot(n, -u_sol_dir) < 0.0) n = -n;                  // caras de dos lados
    vec3 alb = pow(max(v_color.rgb, vec3(0.0)), vec3(2.2)) * (1.0 - v_mat.y) * (1.0 - min(v_emis, 1.0));
    // alfa: profundidad en NDC de la luz (la posicion se reconstruye con la inversa; -9 = vacio)
    o_flujo = vec4(alb * u_sol_color, gl_FragCoord.z * 2.0 - 1.0);
    o_normal = vec4(n, 0.0);
}
"""

# una sonda por pixel: junta el rebote de 48 muestras del RSM en irradiancia SH L1 (a, v) por canal
FS_GI = """
#version 330
uniform sampler2D u_rsm_flujo;   // rgb flujo, a profundidad NDC de la luz (-9 = vacio)
uniform sampler2D u_rsm_normal;
uniform mat4 u_rsm_mat;      // mundo -> uv del RSM
uniform mat4 u_rsm_inv;      // NDC de la luz -> mundo
uniform float u_rsm_radio;   // radio de busqueda (uv)
uniform float u_area;        // m2 del plano de la luz que representa cada muestra
uniform vec4 u_gi_org;
uniform vec3 u_gi_n;
uniform sampler2D u_suelo;
uniform vec4 u_suelo_par;
uniform vec3 u_suelo_y;
const float GI_Y0 = 0.8;
layout(location = 0) out vec4 o_r;
layout(location = 1) out vec4 o_g;
layout(location = 2) out vec4 o_b;
float altura_suelo(vec2 xz) {
    vec2 uv = (xz - u_suelo_par.xy) * u_suelo_par.zw;
    if (u_suelo_y.z <= 0.0 || uv.x < 0.0 || uv.y < 0.0 || uv.x > 1.0 || uv.y > 1.0) return 0.0;
    float d = texture(u_suelo, uv).r;
    return d > 0.9999 ? 0.0 : u_suelo_y.x + d * u_suelo_y.y;
}
void main() {
    ivec2 f = ivec2(gl_FragCoord.xy);
    int nz = int(u_gi_n.z);
    int capa = f.y / nz;
    int iz = f.y - capa * nz;
    vec2 xz = u_gi_org.xy + vec2(float(f.x), float(iz)) * u_gi_org.z;
    vec3 p = vec3(xz.x, altura_suelo(xz) + GI_Y0 + float(capa) * u_gi_org.w, xz.y);
    vec2 uv0 = (u_rsm_mat * vec4(p, 1.0)).xy;
    // espiral dorada (muestras uniformes en el disco), girada distinto en cada sonda
    float rot = fract(sin(dot(vec3(f, capa), vec3(12.9898, 78.233, 37.719))) * 43758.5453) * 6.2831853;
    vec3 a = vec3(0.0);
    vec3 vr = vec3(0.0), vg = vec3(0.0), vb = vec3(0.0);
    for (int k = 0; k < 48; k++) {
        float r = sqrt((float(k) + 0.5) / 48.0) * u_rsm_radio;
        float ang = float(k) * 2.3999632 + rot;
        vec2 uv = uv0 + vec2(cos(ang), sin(ang)) * r;
        if (uv.x < 0.0 || uv.y < 0.0 || uv.x > 1.0 || uv.y > 1.0) continue;
        vec4 fl = texture(u_rsm_flujo, uv);
        if (fl.a < -2.0) continue;
        vec4 qh = u_rsm_inv * vec4(uv * 2.0 - 1.0, fl.a, 1.0);
        vec3 q = qh.xyz / qh.w;
        vec3 nq = texture(u_rsm_normal, uv).xyz;
        vec3 d = q - p;
        float d2 = dot(d, d);
        vec3 dir = d * inversesqrt(max(d2, 1e-4));
        float cq = max(dot(nq, -dir), 0.0);
        vec3 I = fl.rgb * (cq * u_area / (3.14159265 * max(d2, 1.0)));
        a += I;
        vr += I.r * dir;
        vg += I.g * dir;
        vb += I.b * dir;
    }
    o_r = vec4(a.r, vr);
    o_g = vec4(a.g, vg);
    o_b = vec4(a.b, vb);
}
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
uniform sampler2D u_nubes_tex;
uniform float u_nubes_vol;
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
    if (u_nubes_vol > 0.5) {
        vec4 nv = texture(u_nubes_tex, v_ndc * 0.5 + 0.5);
        col = col * nv.a + nv.rgb;
        a_nub = 1.0 - nv.a;
    } else if (d.y > 0.0 && u_nubes > 0.0) {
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

FS_NUBES = """
#version 330
uniform mat4 u_inv_vp;
uniform sampler2D u_prof;
uniform int u_div;
in vec2 v_ndc;
out vec4 f_color;
""" + COMUN + NUBES_GLSL + """
float hg(float c, float g) {
    float g2 = g * g;
    return (1.0 - g2) / pow(1.0 + g2 - 2.0 * g * c, 1.5);        // Henyey-Greenstein * 4pi
}
vec2 esfera(vec3 o, vec3 d, float r) {            // o relativo al centro
    float b = dot(o, d);
    float c = dot(o, o) - r * r;
    float h = b * b - c;
    if (h < 0.0) return vec2(-1.0);
    h = sqrt(h);
    return vec2(-b - h, -b + h);
}
float h21(vec2 p) {
    p = fract(p * vec2(123.34, 456.21));
    p += dot(p, p + 45.32);
    return fract(p.x * p.y);
}
void main() {
    // tapado por la escena en todo el bloque (y su borde): no hay cielo que calcular
    ivec2 b = ivec2(gl_FragCoord.xy) * u_div;
    ivec2 tm = textureSize(u_prof, 0) - 1;
    float cielo = 0.0;
    for (int i = -1; i <= 1; i++)
        for (int j = -1; j <= 1; j++)
            cielo = max(cielo, step(0.99999, texelFetch(u_prof, clamp(b + ivec2(i, j) * u_div, ivec2(0), tm), 0).r));
    if (cielo < 0.5) { f_color = vec4(0.0, 0.0, 0.0, 1.0); return; }
    vec4 w = u_inv_vp * vec4(v_ndc, 1.0, 1.0);
    vec3 d = normalize(w.xyz / w.w - u_cam_pos);
    if (d.y < -0.01 || u_cobertura <= 0.0) { f_color = vec4(0.0, 0.0, 0.0, 1.0); return; }
    vec3 o = vec3(0.0, N_R + max(u_cam_pos.y, 0.0), 0.0);
    float t0 = esfera(o, d, N_R + N_BASE).y;
    float t1 = esfera(o, d, N_R + N_TOPE).y;
    t1 = min(t1, t0 + 16000.0);
    float largo = t1 - t0;
    int pasos = int(clamp(largo / 110.0, 16.0, 36.0));
    float dt = largo / float(pasos);
    vec3 l = -u_sol_dir;
    float mu = dot(d, l);
    float fase = min(mix(hg(mu, 0.5), hg(mu, -0.25), 0.4), 2.4);
    float noche = 1.0 - u_dia;
    vec3 sol = u_sol_color * mix(1.0, 1.6, u_dia);
    vec3 amb_arriba = cielo_g(vec3(0.0, 1.0, 0.0), 0.0) * 1.1;
    vec3 amb_abajo = u_ambiente * vec3(0.55, 0.5, 0.46) + u_sol_color * 0.08 * max(l.y, 0.0);
    float T = 1.0;
    vec3 luz = vec3(0.0);
    float t = t0 + dt * h21(gl_FragCoord.xy);
    float t_primero = -1.0;
    vec3 vto = u_viento * u_t;
    for (int i = 0; i < 36; i++) {
        if (i >= pasos || T < 0.02) break;
        vec3 p = u_cam_pos + d * t;
        float hf = (length(p - u_cam_pos + o) - N_R - N_BASE) / (N_TOPE - N_BASE);
        float den = densidad_nube(p + vto, hf, true);
        if (den > 0.003) {
            if (t_primero < 0.0) t_primero = t;
            // marcha hacia el sol (auto-sombra)
            float od = 0.0, paso = 70.0;
            vec3 q = p;
            for (int j = 0; j < 4; j++) {
                q += l * paso;
                float hq = (length(q - u_cam_pos + o) - N_R - N_BASE) / (N_TOPE - N_BASE);
                od += densidad_nube(q + vto, hq, j < 1) * paso;
                paso *= 2.1;
            }
            float sig = 0.035;
            float directa = exp(-od * sig) * fase;
            float multiple = exp(-od * sig * 0.22) * 0.55;                      // dispersion multiple (casi isotropa)
            float polvo = 1.0 - exp(-den * 2.0 * sig * 160.0);                // "powder": bordes oscuros
            vec3 S = sol * (directa + multiple) * mix(0.5, 1.0, polvo) + mix(amb_abajo, amb_arriba, hf) * 0.9;
            float ext = exp(-den * sig * dt);
            luz += T * S * (1.0 - ext);
            T *= ext;
        }
        t += dt;
    }
    if (t_primero > 0.0) {
        // perspectiva aerea: las nubes lejanas se funden con el horizonte
        float f = 1.0 - exp(-t_primero / 26000.0);
        vec3 hor = cielo_g(d, 0.25);
        luz = mix(luz, hor * (1.0 - T), clamp(f * 1.6, 0.0, 1.0));
    }
    float borde = smoothstep(-0.005, 0.05, d.y);
    f_color = vec4(luz * borde, mix(1.0, T, borde));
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

# bajada de 13 muestras (Jimenez 2014); en el primer nivel promedio de Karis por grupos (sin chispazos)
FS_BLOOM_BAJAR = """
#version 330
uniform sampler2D u_tex;
uniform vec2 u_texel;
uniform float u_karis;
uniform vec3 u_rodilla;      // (aporte en lo oscuro, luminancia inicio, luminancia plena)
in vec2 v_uv;
out vec4 f_color;
vec3 m(float x, float y) { return min(texture(u_tex, v_uv + u_texel * vec2(x, y)).rgb, vec3(300.0)); }
float pk(vec3 c) { return 1.0 / (1.0 + dot(c, vec3(0.2126, 0.7152, 0.0722))); }
void main() {
    vec3 a = m(-2.0, 2.0), b = m(0.0, 2.0), c = m(2.0, 2.0);
    vec3 d = m(-2.0, 0.0), e = m(0.0, 0.0), f = m(2.0, 0.0);
    vec3 g = m(-2.0, -2.0), h = m(0.0, -2.0), i = m(2.0, -2.0);
    vec3 j = m(-1.0, 1.0), k = m(1.0, 1.0), l = m(-1.0, -1.0), n = m(1.0, -1.0);
    vec3 r;
    if (u_karis > 0.5) {
        vec3 g0 = (j + k + l + n) * 0.25;
        vec3 g1 = (a + b + d + e) * 0.25, g2 = (b + c + e + f) * 0.25;
        vec3 g3 = (d + e + g + h) * 0.25, g4 = (e + f + h + i) * 0.25;
        float w0 = 0.5 * pk(g0), w1 = 0.125 * pk(g1), w2 = 0.125 * pk(g2), w3 = 0.125 * pk(g3), w4 = 0.125 * pk(g4);
        r = (g0 * w0 + g1 * w1 + g2 * w2 + g3 * w3 + g4 * w4) / (w0 + w1 + w2 + w3 + w4);
        // rodilla suave: lo oscuro aporta poco resplandor y lo brillante todo (sin corte duro de umbral)
        float lr = dot(r, vec3(0.2126, 0.7152, 0.0722));
        r *= mix(u_rodilla.x, 1.0, smoothstep(u_rodilla.y, u_rodilla.z, lr));
    } else {
        r = e * 0.125 + (a + c + g + i) * 0.03125 + (b + d + f + h) * 0.0625 + (j + k + l + n) * 0.125;
    }
    f_color = vec4(max(r, 0.0), 1.0);
}
"""

# subida con filtro tienda 3x3; se suma (blend ONE, ONE) al nivel de arriba
FS_BLOOM_SUBIR = """
#version 330
uniform sampler2D u_tex;
uniform vec2 u_texel;
uniform float u_peso;
in vec2 v_uv;
out vec4 f_color;
vec3 m(float x, float y) { return texture(u_tex, v_uv + u_texel * vec2(x, y)).rgb; }
void main() {
    vec3 c = m(0.0, 0.0) * 4.0
           + (m(-1.0, 0.0) + m(1.0, 0.0) + m(0.0, -1.0) + m(0.0, 1.0)) * 2.0
           + m(-1.0, -1.0) + m(1.0, -1.0) + m(-1.0, 1.0) + m(1.0, 1.0);
    f_color = vec4(c * (u_peso / 16.0), 1.0);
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
uniform float u_fisico;      // 1: bloom fisico (u_b1 = resplandor normalizado, u_b2 = nivel ancho)
uniform float u_norma;
uniform sampler2D u_sucio;
uniform float u_sucio_k;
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
    if (u_fisico > 0.5) {
        // mezcla que conserva energia: parte de la luz se reparte alrededor en vez de sumarse
        vec3 b = texture(u_b1, v_uv).rgb * u_norma;
        vec3 w = texture(u_b2, v_uv).rgb;
        c = mix(c, b, u_bloom) + w * texture(u_sucio, v_uv).rgb * u_sucio_k * u_bloom;
    } else {
        vec3 b = texture(u_b1, v_uv).rgb * 0.5 + texture(u_b2, v_uv).rgb * 0.8 + texture(u_b3, v_uv).rgb * 1.0;
        c += b * u_bloom;
    }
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


CELDA = 32.0     # m: celdas de la malla horneada para recortar por cascada


def _celdas(verts):
    """Reordena los triangulos de la malla horneada por celda de CELDA x CELDA m (en planta).
    Devuelve (verts reordenados, (primer vertice, cuantos, min xyz, max xyz) por celda)."""
    nt = len(verts) // 3
    if nt < 2000:
        return verts, None
    T = verts[:nt * 3, :3].reshape(nt, 3, 3)
    cen = T.mean(axis=1)
    ix = np.floor(cen[:, 0] / CELDA).astype(np.int64)
    iz = np.floor(cen[:, 2] / CELDA).astype(np.int64)
    ix -= ix.min()
    iz -= iz.min()
    cid = ix * (int(iz.max()) + 1) + iz
    orden = np.argsort(cid, kind="stable")
    cid = cid[orden]
    T = T[orden]
    verts = np.ascontiguousarray(verts[:nt * 3].reshape(nt, 3, -1)[orden].reshape(nt * 3, -1))
    ini = np.concatenate([[0], np.flatnonzero(np.diff(cid)) + 1])
    lo = np.minimum.reduceat(T.min(axis=1), ini)
    hi = np.maximum.reduceat(T.max(axis=1), ini)
    cnt = np.diff(np.concatenate([ini, [nt]]))
    return verts, (ini * 3, cnt * 3, lo.astype("f8"), hi.astype("f8"))


def _rangos_celdas(celdas, M):
    """[(primer vertice, cuantos)] de las celdas cuya caja cae dentro del cuadro de la cascada M
    (las celdas vecinas visibles se juntan en un solo dibujo)."""
    if celdas is None:
        return None
    ini, cnt, lo, hi = celdas
    # extremos de la caja proyectada en x/y de la luz: centro +- semi-extension por |fila|
    c = 0.5 * (lo + hi)
    h = 0.5 * (hi - lo)
    vis = np.ones(len(ini), dtype=bool)
    for k in (0, 1):
        f = M[k, :3]
        x = c @ f + M[k, 3]
        e = h @ np.abs(f)
        vis &= (x - e < 1.15) & (x + e > -1.15)       # misma holgura que las instancias
    idx = np.flatnonzero(vis)
    if not len(idx):
        return []
    rangos = []
    a, b = int(ini[idx[0]]), int(cnt[idx[0]])
    for j in idx[1:]:
        j0, jn = int(ini[j]), int(cnt[j])
        if j0 == a + b:
            b += jn
        else:
            rangos.append((a, b))
            a, b = j0, jn
    rangos.append((a, b))
    return rangos


def _esferas_csm(vp, cam, cam_dir, cortes):
    """Esfera envolvente de cada tramo de la vista [n, f]: (centro, radio). El radio no depende de hacia
    donde se mira (solo del fov), asi que girar la camara no cambia el tamano del texel: sin parpadeo."""
    cam = np.asarray(cam, dtype="f8")
    fw = np.asarray(cam_dir, dtype="f8")
    fw = fw / max(np.linalg.norm(fw), 1e-6)
    inv = np.linalg.inv(np.asarray(vp, dtype="f8"))
    k = 0.0
    for x in (-1.0, 1.0):
        for y in (-1.0, 1.0):
            q = inv @ np.array((x, y, 1.0, 1.0))
            ray = q[:3] / q[3] - cam
            t = np.dot(ray, fw)
            if t > 1e-6:
                k = max(k, float(np.linalg.norm(ray / t - fw)))
    k = min(k, 3.0)
    out = []
    for n, f in zip(cortes[:-1], cortes[1:]):
        cz = min(f, 0.5 * (n + f) * (1.0 + k * k))
        r = max(np.hypot(cz - n, n * k), np.hypot(f - cz, f * k))
        r = float(np.ceil(r * 2.0) / 2.0)          # en pasos de 0.5 m (el zoom no hace temblar el texel)
        out.append((cam + fw * cz, r))
    return out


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
        self.p_bl_bajar = ctx.program(vertex_shader=VS_QUAD, fragment_shader=FS_BLOOM_BAJAR)
        self.p_bl_subir = ctx.program(vertex_shader=VS_QUAD, fragment_shader=FS_BLOOM_SUBIR)
        self.p_nubes = ctx.program(vertex_shader=VS_CIELO, fragment_shader=FS_NUBES)
        self.mundo = (self.p_est, self.p_caja, self.p_part)
        self.p_ssr = ctx.program(vertex_shader=VS_QUAD, fragment_shader=FS_SSR)
        self.p_sprite = ctx.program(vertex_shader=VS_SPRITE, fragment_shader=FS_SPRITE)
        self.p_amb = ctx.program(vertex_shader=VS_AMBIENTE, fragment_shader=FS_SPRITE)
        self.p_ssr_mezcla = ctx.program(vertex_shader=VS_QUAD, fragment_shader=FS_SSR_MEZCLA)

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
        self.vao_nubes = ctx.vertex_array(self.p_nubes, [(self.vbo_quad, "2f 8x", "in_vert")])
        self.vao_brillo = vao_quad(self.p_brillo)
        self.vao_ssr = vao_quad(self.p_ssr)
        # particulas HD: un quad por particula (instancias de 16 floats)
        fmt_s = "3f 3f 4f 1f 3f 1f 1f/i"
        attrs_s = ("in_offset", "in_scale", "in_color", "in_emis", "in_vel", "in_semilla", "in_vida")
        self.buf_spr_t = ctx.buffer(reserve=64 * 4096, dynamic=True)
        self.buf_spr_b = ctx.buffer(reserve=64 * 4096, dynamic=True)
        quad_s = (self.vbo_quad, "2f 8x", "in_vert")
        self.vao_spr_t = ctx.vertex_array(self.p_sprite, [quad_s, (self.buf_spr_t, fmt_s, *attrs_s)])
        self.vao_spr_b = ctx.vertex_array(self.p_sprite, [quad_s, (self.buf_spr_b, fmt_s, *attrs_s)])
        sem = np.random.default_rng(7).random((max(AMB_POLVO, AMB_LUCES), 4)).astype("f4")
        self.buf_amb = ctx.buffer(sem.tobytes())
        self.vao_amb = ctx.vertex_array(self.p_amb, [quad_s, (self.buf_amb, "4f/i", "in_semilla")])
        self.vao_ssr_mezcla = vao_quad(self.p_ssr_mezcla)
        self.vao_bajar = vao_quad(self.p_bajar)
        self.vao_blur = vao_quad(self.p_blur)
        self.vao_tono = vao_quad(self.p_tono)
        self.vao_bl_bajar = vao_quad(self.p_bl_bajar)
        self.vao_bl_subir = vao_quad(self.p_bl_subir)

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
                                       depth_attachment=self._prof_hdr(ctx, ancho, alto))
        # reflejos en pantalla: el mundo opaco tambien escribe normal/rugosidad/peso y el reflejo de entorno
        self.tex_gssr = textura((ancho, alto), 4, "f2")
        self.tex_genv = textura((ancho, alto), 4, "f2")
        for t in (self.tex_gssr, self.tex_genv):
            t.filter = (moderngl.NEAREST, moderngl.NEAREST)
        self.fbo_mundo = ctx.framebuffer([self.tex_hdr, self.tex_gssr, self.tex_genv], self.tex_prof)
        self.fbo_glimpiar = ctx.framebuffer([self.tex_gssr, self.tex_genv])
        self.fbo_hdr_color = ctx.framebuffer([self.tex_hdr])     # sin profundidad: el SSR la lee
        self.tex_ssr_src = ctx.texture((ancho, alto), 4, dtype="f2")
        self.tex_ssr_src.repeat_x = self.tex_ssr_src.repeat_y = False
        self.tex_ssr_src.build_mipmaps()
        self.tex_ssr_src.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR)
        self.ssr_mips = float(int(np.log2(max(ancho, alto))))
        self.tex_ssr = textura((max(1, ancho // 2), max(1, alto // 2)), 4, "f2")
        self.fbo_ssr = ctx.framebuffer([self.tex_ssr])
        # cadena de bloom: 1/2, 1/4, 1/8
        self.bloom = []
        for div in (2, 4, 8):
            tam = (max(1, ancho // div), max(1, alto // div))
            a, b = textura(tam, 3, "f2"), textura(tam, 3, "f2")
            self.bloom.append((tam, a, ctx.framebuffer([a]), b, ctx.framebuffer([b])))
        # cadena del bloom fisico: 1/2 .. 1/64
        self.bloom_f = []
        for i in range(BLOOM_NIVELES):
            div = 2 ** (i + 1)
            tam = (max(1, ancho // div), max(1, alto // div))
            t = textura(tam, 3, "f2")
            self.bloom_f.append((tam, t, ctx.framebuffer([t])))
        self.tex_sucio = self._suciedad_lente()
        # sombras
        # atlas de 2x2 cascadas; el mismo atlas se lee con comparacion (PCF) y sin ella (bloqueadores)
        self.tex_sombra = ctx.depth_texture((2 * CSM_RES, 2 * CSM_RES))
        self.tex_sombra.filter = (moderngl.LINEAR, moderngl.LINEAR)
        self.tex_sombra.compare_func = "<="
        self.tex_sombra.repeat_x = self.tex_sombra.repeat_y = False
        self.fbo_sombra = ctx.framebuffer(depth_attachment=self.tex_sombra)
        self.samp_sombra_d = ctx.sampler(texture=self.tex_sombra, filter=(moderngl.NEAREST, moderngl.NEAREST),
                                         repeat_x=False, repeat_y=False, compare_func="")
        self.csm = [None] * 4          # por cascada: (matriz mundo->cuadro, parametros) del ultimo dibujo
        self.csm_cuadro = 0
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
        # nubes volumetricas: ruido 3D + paso a media resolucion
        vol = nubes_mod.generar()
        self.tex_vol = ctx.texture3d(vol.shape[:3][::-1], 4, vol.tobytes())
        self.tex_vol.build_mipmaps()
        self.tex_vol.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR)
        self.tex_vol.repeat_x = self.tex_vol.repeat_y = self.tex_vol.repeat_z = True
        tam = (max(1, ancho // NUBES_DIV), max(1, alto // NUBES_DIV))
        self.tex_nubes = textura(tam, 4, "f2")
        self.fbo_nubes = ctx.framebuffer([self.tex_nubes])
        self.vao_est = None
        self.vao_s_est = None
        self.vbo_est = None
        # iluminacion global: programas, mapa de sombras reflectivo y volumen de sondas
        self.p_rsm_est = ctx.program(vertex_shader=VS_ESTATICO, fragment_shader=FS_RSM)
        self.p_rsm_caja = ctx.program(vertex_shader=VS_CAJAS, fragment_shader=FS_RSM)
        self.p_gi = ctx.program(vertex_shader=VS_QUAD, fragment_shader=FS_GI)
        self.vao_gi = ctx.vertex_array(self.p_gi, [(self.vbo_quad, "2f 8x", "in_vert")])
        self.vao_rsm_est = None
        self.tex_rsm = []
        for _ in range(2):
            t = ctx.texture((GI_RSM_RES, GI_RSM_RES), 4, dtype="f2")
            t.filter = (moderngl.NEAREST, moderngl.NEAREST)
            t.repeat_x = t.repeat_y = False
            self.tex_rsm.append(t)
        self.rb_rsm = ctx.depth_renderbuffer((GI_RSM_RES, GI_RSM_RES))
        self.fbo_rsm = ctx.framebuffer(self.tex_rsm, self.rb_rsm)
        nx, ny, nz = GI_N
        self.tex_gi = [textura((nx, ny * nz), 4, "f2") for _ in range(3)]
        self.fbo_gi = ctx.framebuffer(self.tex_gi)
        self.fbo_gi.clear(0.0, 0.0, 0.0, 0.0)
        self.gi = None           # (origen x, origen z) del volumen ya calculado
        self.gi_cuadro = 0
        self.tex_techo = ctx.depth_texture((1, 1))
        self.tex_techo.compare_func = ""
        self.techo_par = (0.0, 0.0, 1.0, 1.0)
        self.techo_y = (0.0, 1.0, 0.0)
        self.estaticos = []      # grupos instanciados del escenario (ver _cargar_instancias)
        self._cull = None
        self.celdas = None       # malla horneada partida en celdas: (primero, cuantos, min, max)
        self._cull_ver = 0       # cambia cada vez que cambia el recorte de instancias
        self._csm_cache = {}     # cascada -> (clave, lotes de instancias, rangos de la malla horneada)

    def _prof_hdr(self, ctx, ancho, alto):
        """Profundidad de la escena como textura: el paso de nubes la lee para saltarse lo tapado."""
        self.tex_prof = ctx.depth_texture((ancho, alto))
        self.tex_prof.compare_func = ""
        self.tex_prof.filter = (moderngl.NEAREST, moderngl.NEAREST)
        return self.tex_prof

    # ------------------------------------------------------------------
    def cargar_malla(self, verts, instancias=None):
        if self.vao_est is not None:
            self.vao_est.release()
            self.vao_s_est.release()
            self.vao_rsm_est.release()
            self.vbo_est.release()
        verts, self.celdas = _celdas(np.ascontiguousarray(verts, dtype="f4"))
        self._csm_cache = {}
        self.vbo_est = self.ctx.buffer(verts.tobytes())
        self.vao_est = self.ctx.vertex_array(
            self.p_est, [(self.vbo_est, "3f 3f 3f 1f 1f", "in_pos", "in_normal", "in_color", "in_emis", "in_mat")])
        # mismo VBO, solo posiciones para la pasada de sombras
        self.vao_s_est = self.ctx.vertex_array(self.p_s_est, [(self.vbo_est, "3f 32x", "in_pos")])
        self.vao_rsm_est = self.ctx.vertex_array(
            self.p_rsm_est, [(self.vbo_est, "3f 3f 3f 1f 1f", "in_pos", "in_normal", "in_color", "in_emis", "in_mat")])
        self.gi = None
        self._hornear_suelo(verts)
        self._cargar_instancias(instancias or [])
        self._hornear_techo(verts)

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
                for buf, vao in v.get("sombra", {}).values():
                    vao.release()
                    buf.release()
                if "vao_rsm" in v:
                    v["vao_rsm"].release()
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
        self._cull_ver += 1
        for g in self.estaticos:
            d = np.sqrt(((g["pos"] - cam) ** 2).sum(axis=1)) - g["radio"]
            vis = d < (HIERBA_R if g["veg"] else alcance)
            if g["lod"] is None:
                partes = [vis]
            else:
                cerca = vis & (d < LOD_ESTATICO_D)
                partes = [cerca, vis & ~cerca]
            for v, m in zip(g["var"], partes):
                # de cerca a lejos: cada cascada de sombra dibuja solo las primeras instancias
                idx = np.flatnonzero(m)
                orden = np.argsort(d[idx], kind="stable")
                idx = idx[orden]
                v["d"] = d[idx]
                v["sel"] = g["datos"][idx]
                v["pos"] = g["pos"][idx].astype("f8")
                v["rad"] = g["radio"][idx].astype("f8")
                v["n"] = self._subir(v["buf"], v["sel"]) if len(idx) else 0

    def _lotes_estaticos(self, vegetacion=False):
        return [(v["vao"], v["vao_s"], v["n"]) for g in self.estaticos if g["veg"] == vegetacion
                for v in g["var"] if v["n"]]

    def _lotes_sombra(self, vegetacion, limite, cascada=None, M=None, minimo=0.0, cubo=False, rsm=False):
        """(vao de sombra, cuantas) de las instancias estaticas a menos de `limite` metros de la camara.
        Con la matriz de luz M, solo las que caen dentro del cuadro de esa cascada (vistas desde el sol:
        asi entran tambien las sombras largas de objetos lejanos y sobran los que quedan a un lado)."""
        out = []
        for g in self.estaticos:
            if g["veg"] != vegetacion:
                continue
            for v in g["var"]:
                if not v["n"]:
                    continue
                n = min(v["n"], int(np.searchsorted(v["d"], limite)))
                if not n:
                    continue
                if M is None:
                    out.append((v["vao_s"], n))
                    continue
                P = v["pos"][:n]
                rad = v["rad"][:n]
                k = 1.15 + rad * float(np.linalg.norm(M[0, :3]))       # holgura: el recorte se reusa unos cuadros
                dentro = (np.abs(P @ M[0, :3] + M[0, 3]) < k) & (np.abs(P @ M[1, :3] + M[1, 3]) < k)
                if minimo > 0.0:
                    dentro &= rad > minimo                            # mas chico que unos texeles: no se nota
                m = int(dentro.sum())
                if m == 0:
                    continue
                if m == n and not cubo:
                    out.append((self._vao_rsm(v, v["buf"], "vao_rsm") if rsm else v["vao_s"], n))
                    continue
                sb = v.setdefault("sombra", {})
                if cascada not in sb:
                    buf = self.ctx.buffer(reserve=max(80 * m, 80), dynamic=True)
                    # cubo: en la cascada mas lejana basta la caja de cada objeto (como en graficos clasicos)
                    geo, vbo = self._geo(0 if cubo else v["t"])
                    if rsm:
                        vao = self.ctx.vertex_array(self.p_rsm_caja, [geo, (buf, "16f 4f/i", "in_model", "in_color")])
                    else:
                        vao = self.ctx.vertex_array(
                            self.p_s_caja, [(vbo, "3f 28x", "in_pos"), (buf, "16f 4f/i", "in_model", "in_color")])
                    sb[cascada] = (buf, vao)
                buf, vao = sb[cascada]
                if 80 * m > buf.size:
                    buf.orphan(80 * m * 2)
                buf.write(np.ascontiguousarray(v["sel"][:n][dentro]).tobytes())
                out.append((vao, m))
        return out

    def _vao_rsm(self, v, buf, clave):
        if clave not in v:
            geo, _ = self._geo(v["t"])
            v[clave] = self.ctx.vertex_array(self.p_rsm_caja, [geo, (buf, "16f 4f/i", "in_model", "in_color")])
        return v[clave]

    def _hornear_techo(self, verts):
        """Mapa de alturas visto desde arriba (la superficie mas alta por celda): techos, muros, cerros y
        utileria grande. Con el se calcula cuanto cielo ve cada punto (oclusion del cielo)."""
        ctx = self.ctx
        self.techo_y = (0.0, 1.0, 0.0)
        if len(verts) < 3:
            return
        P = verts[:, :3]
        lo, hi = P.min(axis=0).astype("f8"), P.max(axis=0).astype("f8")
        sx, sz = max(hi[0] - lo[0], 1.0), max(hi[2] - lo[2], 1.0)
        y0, ry = lo[1] - 1.0, max(hi[1] - lo[1] + 40.0, 1.0)
        res = (int(np.clip(sx / TECHO_TEXEL, 64, 4096)), int(np.clip(sz / TECHO_TEXEL, 64, 4096)))
        tex = ctx.depth_texture(res)
        fbo = ctx.framebuffer(depth_attachment=tex)
        M = np.zeros((4, 4))
        M[0, 0], M[0, 3] = 2.0 / sx, -1.0 - 2.0 * lo[0] / sx
        M[1, 2], M[1, 3] = 2.0 / sz, -1.0 - 2.0 * lo[2] / sz
        M[2, 1], M[2, 3] = -2.0 / ry, 1.0 + 2.0 * y0 / ry      # mas alto = mas cerca
        M[3, 3] = 1.0
        fbo.use()
        fbo.clear(depth=1.0)
        ctx.enable(moderngl.DEPTH_TEST)
        ctx.disable(moderngl.CULL_FACE)
        self._matriz(self.p_s_est, "u_vp", M)
        self.vao_s_est.render(moderngl.TRIANGLES)
        # escenario instanciado (sin vegetacion ni arboles: sus copas dejan pasar luz)
        self._matriz(self.p_s_caja, "u_vp", M)
        sin = _SIN_LOD_ESTATICO()
        for g in self.estaticos:
            if g["veg"] or g["t"] in sin:
                continue
            buf = ctx.buffer(np.ascontiguousarray(g["datos"]).tobytes())
            _, vbo = self._geo(g["t"])
            vao = ctx.vertex_array(self.p_s_caja, [(vbo, "3f 28x", "in_pos"), (buf, "16f 4f/i", "in_model", "in_color")])
            vao.render(moderngl.TRIANGLES, instances=len(g["datos"]))
            vao.release()
            buf.release()
        fbo.release()
        tex.compare_func = ""
        tex.filter = (moderngl.NEAREST, moderngl.NEAREST)
        tex.repeat_x = tex.repeat_y = False
        self.tex_techo.release()
        self.tex_techo = tex
        self.techo_par = (float(lo[0]), float(lo[2]), float(1.0 / sx), float(1.0 / sz))
        self.techo_y = (float(y0), float(ry), 1.0)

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

    def _suciedad_lente(self):
        """Textura procedural de suciedad de la lente de la camara corporal: gotas secas, polvo y un par de rayones;
        solo se ve donde el resplandor ancho la ilumina (sol de frente, explosiones, faros)."""
        w, h = 320, 180
        rng = np.random.default_rng(1971)
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        img = np.zeros((h, w), np.float32)
        for _ in range(70):                      # gotas secas: anillos suaves con el borde mas marcado
            cx, cy = rng.uniform(0, w), rng.uniform(0, h)
            r = rng.uniform(2.5, 14.0)
            d = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / r
            img += rng.uniform(0.15, 0.55) * np.clip(1 - d, 0, 1) ** 0.6 * (0.55 + 0.45 * np.clip(d * 1.4, 0, 1))
        for _ in range(500):                     # polvo fino
            cx, cy = rng.uniform(0, w), rng.uniform(0, h)
            r = rng.uniform(0.6, 1.8)
            img += rng.uniform(0.2, 0.7) * np.exp(-((xx - cx) ** 2 + (yy - cy) ** 2) / (r * r))
        for _ in range(3):                       # rayones / pasada de manga
            x0, y0 = rng.uniform(0, w), rng.uniform(0, h)
            a = rng.uniform(0, np.pi)
            nx, ny = -np.sin(a), np.cos(a)
            d = np.abs((xx - x0) * nx + (yy - y0) * ny)
            img += 0.25 * np.exp(-(d / 1.2) ** 2)
        # mas sucio hacia los bordes (donde se limpia menos)
        v = np.sqrt(((xx / w - 0.5) * 1.6) ** 2 + ((yy / h - 0.5) * 1.6) ** 2)
        img *= 0.45 + 0.9 * v
        img = np.clip(img, 0, 1.5) / 1.5
        rgb = np.stack([img * 1.0, img * 0.95, img * 0.85], -1).astype("f4")
        t = self.ctx.texture((w, h), 3, rgb[::-1].tobytes(), dtype="f4")
        t.filter = (moderngl.LINEAR, moderngl.LINEAR)
        t.repeat_x = t.repeat_y = False
        return t

    def _bloom_fisico(self):
        """Cadena de bajada (13 muestras, Karis en el primer nivel) y subida acumulada con filtro tienda."""
        ctx = self.ctx
        fuente, ftam = self.tex_hdr, (self.ancho, self.alto)
        for i, (tam, t, f) in enumerate(self.bloom_f):
            self._pantalla(f, self.p_bl_bajar, self.vao_bl_bajar, fuente,
                           texel=(1.0 / ftam[0], 1.0 / ftam[1]), karis=1.0 if i == 0 else 0.0,
                           rodilla=BLOOM_RODILLA)
            fuente, ftam = t, tam
        ctx.enable(moderngl.BLEND)
        ctx.blend_func = moderngl.ONE, moderngl.ONE
        for i in range(len(self.bloom_f) - 1, 0, -1):
            tam, t, _ = self.bloom_f[i]
            self._pantalla(self.bloom_f[i - 1][2], self.p_bl_subir, self.vao_bl_subir, t,
                           texel=(BLOOM_RADIO / tam[0], BLOOM_RADIO / tam[1]), peso=1.0)
        ctx.disable(moderngl.BLEND)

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

    def _sombras(self, e, sol_dir, lotes, alcance, tiempo):
        """Dibuja las cascadas que tocan este cuadro en el atlas. Devuelve cuantas cascadas hay."""
        ctx = self.ctx
        cam = np.asarray(e["cam_pos"], dtype="f8")
        if CSM:
            cortes = list(CSM_CORTES)
            cortes[-1] = max(min(cortes[-1], alcance * 0.8), cortes[-2] + 20.0)
            esferas = _esferas_csm(e["vp"], cam, e["cam_dir"], cortes)
            periodos = CSM_PERIODO
        else:
            fr = np.asarray(e["cam_dir"], dtype="f8").copy()
            fr[1] = 0.0
            fr /= max(np.linalg.norm(fr), 1e-6)
            esferas = [(cam + fr * SOMBRA_RADIO * 0.45, SOMBRA_RADIO)]
            periodos = (1,)
        self.csm_cuadro += 1
        fbo = self.fbo_sombra
        hecho = False
        for i, (c, r) in enumerate(esferas):
            prev = self.csm[i]
            fresca = (prev is None or prev[4] != CSM or prev[3] != r or not CSM
                      or (self.csm_cuadro + CSM_DESFASE[i]) % periodos[i] == 0
                      or float(np.linalg.norm(prev[2] - c)) > r * 0.12)
            if not fresca:
                continue
            if not hecho:
                fbo.use()
                ctx.enable(moderngl.DEPTH_TEST)
                ctx.disable(moderngl.BLEND)
                ctx.disable(moderngl.CULL_FACE)
                ctx.polygon_offset = (1.6, 4.0)
                hecho = True
            prof = r + 160.0 if CSM else SOMBRA_PROF
            M = _ortho_luz(sol_dir, c, r, prof, CSM_RES)
            vista = ((i % 2) * CSM_RES, (i // 2) * CSM_RES, CSM_RES, CSM_RES)
            fbo.viewport = vista
            fbo.clear(depth=1.0, viewport=vista)
            # recorte (malla horneada por celdas + instancias) visto desde el sol; se reusa mientras la
            # cascada no se mueva mas de un 10% de su radio
            clave = (CSM, r, tuple(np.round(c / (0.1 * r))), tuple(np.round(sol_dir, 3)), self._cull_ver)
            cache = self._csm_cache.get(i)
            if cache is None or cache[0] != clave:
                if CSM:
                    texel = 2.0 * r / CSM_RES
                    inst = self._lotes_sombra(False, np.inf, i, M, 2.0 * texel if i >= 2 else 0.0, i == 3)
                    rangos = _rangos_celdas(self.celdas, M)
                else:
                    inst, rangos = self._lotes_sombra(False, np.inf), None
                cache = (clave, inst, rangos)
                self._csm_cache[i] = cache
            _, inst, rangos = cache
            if self.vao_s_est is not None:
                self._matriz(self.p_s_est, "u_vp", M)
                if rangos is None:
                    self.vao_s_est.render(moderngl.TRIANGLES)
                else:
                    for a, b in rangos:
                        self.vao_s_est.render(moderngl.TRIANGLES, vertices=b, first=a)
            ps = self.p_s_caja
            self._matriz(ps, "u_vp", M)
            for rr, n in lotes:
                rr["vao_s"].render(moderngl.TRIANGLES, instances=n)
            for vao_s, n in inst:
                vao_s.render(moderngl.TRIANGLES, instances=n)
            if CSM and i < CSM_VEG:
                veg = self._lotes_sombra(True, float(np.linalg.norm(c - cam)) + r + 2.0)
                if veg:
                    self._u(ps, "u_ondear", 1.0)
                    self._u(ps, "u_t", tiempo)
                    self._u(ps, "u_cam_pos", tuple(float(x) for x in cam))
                    self._u(ps, "u_hierba_r", HIERBA_R)
                    for vao_s, n in veg:
                        vao_s.render(moderngl.TRIANGLES, instances=n)
                    self._u(ps, "u_ondear", 0.0)
            texel = 2.0 * r / CSM_RES
            par = (texel, 0.5 / prof, 0.5 / r, 1.0 / CSM_RES)
            self.csm[i] = (BIAS @ M, par, c, r, CSM)
        if hecho:
            ctx.polygon_offset = (0.0, 0.0)
            fbo.viewport = (0, 0, 2 * CSM_RES, 2 * CSM_RES)
        return len(esferas)

    def _particulas_hd(self, e, L, tr, dia):
        """Humo/polvo (mezcla alfa, de atras hacia adelante), fuego/chispas (aditivo) y particulas del ambiente.
        Se dibujan sin buffer de profundidad: cada sprite compara contra la profundidad de la escena."""
        br = e.get("brillo")
        hay_b = br is not None and len(br) and br.shape[1] == 16
        amb = []
        if PARTICULAS and L["u_niebla_mov"] < 0.5:
            if dia > 0.45 and float(np.max(L["u_sol_color"])) > 0.3:
                amb.append((1.0, AMB_POLVO, (22.0, 10.0, 22.0)))
            elif dia < 0.2 and any(g["veg"] for g in self.estaticos):
                amb.append((2.0, AMB_LUCES, (40.0, 6.0, 40.0)))
        if tr is None and not hay_b and not amb:
            return
        ctx = self.ctx
        self.fbo_hdr_color.use()
        ctx.disable(moderngl.DEPTH_TEST)
        ctx.enable(moderngl.BLEND)
        ctx.blend_func = moderngl.ONE, moderngl.ONE_MINUS_SRC_ALPHA     # premultiplicado: alfa 0 = aditivo
        self.tex_prof.use(0)
        inv = np.linalg.inv(np.asarray(e["vp"], dtype="f8"))
        for p in (self.p_sprite, self.p_amb):
            self._comunes(p, e, L)
            self._matriz(p, "u_inv_vp", inv)
            self._u(p, "u_prof", 0)
            self._u(p, "u_res", (float(self.ancho), float(self.alto)))
        ps = self.p_sprite
        if tr is not None and len(tr):
            cam = np.asarray(e["cam_pos"], dtype="f4")
            orden = np.argsort(-((tr[:, 0:3] - cam) ** 2).sum(axis=1))      # de atras hacia adelante
            n = self._subir(self.buf_spr_t, tr[orden])
            self._u(ps, "u_tipo", 0.0)
            self.vao_spr_t.render(moderngl.TRIANGLE_STRIP, instances=n)
        if hay_b:
            n = self._subir(self.buf_spr_b, br)
            self._u(ps, "u_tipo", 1.0)
            self.vao_spr_b.render(moderngl.TRIANGLE_STRIP, instances=n)
        pa = self.p_amb
        for tipo, n, caja in amb:
            self._u(pa, "u_tipo", 2.0)
            self._u(pa, "u_amb_tipo", tipo)
            self._u(pa, "u_caja", caja)
            self.vao_amb.render(moderngl.TRIANGLE_STRIP, instances=n)
        ctx.disable(moderngl.BLEND)
        ctx.enable(moderngl.DEPTH_TEST)
        self.fbo_hdr.use()
        self.fbo_hdr.depth_mask = False

    def _ssr(self, e):
        """Reflejos en pantalla sobre la escena opaca + cielo (antes de transparentes y del arma)."""
        ctx = self.ctx
        ctx.copy_framebuffer(self.tex_ssr_src, self.fbo_hdr)
        self.tex_ssr_src.build_mipmaps()
        ctx.disable(moderngl.DEPTH_TEST)
        ctx.disable(moderngl.BLEND)
        self.fbo_ssr.use()
        self.fbo_ssr.clear(0.0, 0.0, 0.0, 0.0)
        p = self.p_ssr
        self.tex_prof.use(0)
        self.tex_gssr.use(1)
        self.tex_genv.use(2)
        self.tex_ssr_src.use(3)
        vp = np.asarray(e["vp"], dtype="f8")
        for k, v in (("u_prof", 0), ("u_gssr", 1), ("u_genv", 2), ("u_color", 3),
                     ("u_cam_pos", tuple(float(x) for x in e["cam_pos"])),
                     ("u_res", (float(self.ancho), float(self.alto))), ("u_mips", self.ssr_mips)):
            self._u(p, k, v)
        self._matriz(p, "u_vp", vp)
        self._matriz(p, "u_inv_vp", np.linalg.inv(vp))
        self.vao_ssr.render(moderngl.TRIANGLE_STRIP)
        # suma a resolucion completa
        ctx.enable(moderngl.BLEND)
        ctx.blend_func = moderngl.ONE, moderngl.ONE
        self.fbo_hdr_color.use()
        self.tex_ssr.use(0)
        self._u(self.p_ssr_mezcla, "u_ssr", 0)
        self._u(self.p_ssr_mezcla, "u_gssr", 1)
        self.vao_ssr_mezcla.render(moderngl.TRIANGLE_STRIP)
        ctx.disable(moderngl.BLEND)
        ctx.enable(moderngl.DEPTH_TEST)
        self.fbo_hdr.use()
        self.fbo_hdr.depth_mask = False

    def _iluminacion_global(self, e, sol_dir, sol_col, fuerza):
        """Rebote del sol: RSM alrededor del jugador -> volumen de sondas SH L1. Devuelve el peso del rebote."""
        if not GI or fuerza <= 0.0 or self.vao_rsm_est is None:
            return 0.0
        self.gi_cuadro += 1
        nx, ny, nz = GI_N
        ph, pv = GI_PASO
        cam = np.asarray(e["cam_pos"], dtype="f8")
        fr = np.asarray(e["cam_dir"], dtype="f8").copy()
        fr[1] = 0.0
        fr /= max(np.linalg.norm(fr), 1e-6)
        centro = cam + fr * 12.0
        org = (np.floor((centro[0] - 0.5 * (nx - 1) * ph) / ph) * ph,
               np.floor((centro[2] - 0.5 * (nz - 1) * ph) / ph) * ph)
        clave = (org, tuple(np.round(sol_dir, 3)))
        if self.gi is not None and self.gi[1] == clave[1] and self.gi_cuadro % GI_PERIODO:
            return GI_K
        ctx = self.ctx
        c = np.array((org[0] + 0.5 * (nx - 1) * ph, cam[1], org[1] + 0.5 * (nz - 1) * ph))
        M = _ortho_luz(sol_dir, c, GI_RSM_R, GI_RSM_R + 140.0, GI_RSM_RES)
        # 1) mapa de sombras reflectivo
        self.fbo_rsm.use()
        self.fbo_rsm.clear(0.0, 0.0, 0.0, -9.0, depth=1.0)
        ctx.enable(moderngl.DEPTH_TEST)
        ctx.disable(moderngl.BLEND)
        ctx.disable(moderngl.CULL_FACE)
        flujo = tuple(float(x) * fuerza for x in sol_col)
        for pr in (self.p_rsm_est, self.p_rsm_caja):
            self._matriz(pr, "u_vp", M)
            self._u(pr, "u_sol_dir", tuple(float(x) for x in sol_dir))
            self._u(pr, "u_sol_color", flujo)
        rangos = _rangos_celdas(self.celdas, M)
        if rangos is None:
            self.vao_rsm_est.render(moderngl.TRIANGLES)
        else:
            for a, b in rangos:
                self.vao_rsm_est.render(moderngl.TRIANGLES, vertices=b, first=a)
        # instancias: solo las que caen en el RSM visto desde el sol (recorte reusado mientras no cambie)
        ck = (org, clave[1], self._cull_ver)
        cache = self._csm_cache.get("rsm")
        if cache is None or cache[0] != ck:
            limite = float(np.linalg.norm(c - cam)) + GI_RSM_R * 1.45
            cache = (ck, self._lotes_sombra(False, limite, "rsm", M, 0.5, rsm=True))
            self._csm_cache["rsm"] = cache
        for vao, n in cache[1]:
            vao.render(moderngl.TRIANGLES, instances=n)
        # 2) sondas
        self.fbo_gi.use()
        ctx.disable(moderngl.DEPTH_TEST)
        pg = self.p_gi
        for i, t in enumerate(self.tex_rsm):
            t.use(i)
        self.tex_suelo.use(3)
        for k, val in (("u_rsm_flujo", 0), ("u_rsm_normal", 1), ("u_suelo", 3),
                       ("u_rsm_radio", GI_RADIO * 0.5 / GI_RSM_R),
                       ("u_area", float(np.pi * GI_RADIO ** 2 / 48.0)),
                       ("u_gi_org", (float(org[0]), float(org[1]), ph, pv)), ("u_gi_n", (float(nx), float(ny), float(nz))),
                       ("u_suelo_par", self.suelo_par), ("u_suelo_y", self.suelo_y)):
            self._u(pg, k, val)
        self._matriz(pg, "u_rsm_mat", BIAS @ M)
        self._matriz(pg, "u_rsm_inv", np.linalg.inv(M))
        self.vao_gi.render(moderngl.TRIANGLE_STRIP)
        ctx.enable(moderngl.DEPTH_TEST)
        self.gi = clave
        return GI_K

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
        ncsm = 0
        if fuerza > 0.0:
            ncsm = self._sombras(e, sol_dir, lotes, alcance, tiempo)
        gi_rebote = self._iluminacion_global(e, sol_dir, sol_col, fuerza)
        gi_org = self.gi[0] if self.gi is not None else (0.0, 0.0)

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
            "u_vol": 8, "u_clima": 9, "u_nubes_vol": 1.0 if NUBES_VOL else 0.0,
            "u_cobertura": float(e.get("nubes", 0.55)), "u_viento": (9.0, 0.0, 4.0),
            "u_sombra_par": (0.0, 1.0 + 1.2 * (1.0 - dia) if not CSM else 1.0 + 0.6 * (1.0 - dia),
                             fuerza if ncsm else 0.0, 1.0 if CSM else 0.0),
            "u_ncsm": ncsm, "u_sombra_d": 12,
            "u_gi_on": 1.0 if GI else 0.0, "u_gi_rebote": float(gi_rebote),
            "u_gi_r": 13, "u_gi_g": 14, "u_gi_b": 15, "u_techo": 16,
            "u_gi_org": (float(gi_org[0]), float(gi_org[1]), GI_PASO[0], GI_PASO[1]),
            "u_gi_n": tuple(float(x) for x in GI_N),
            "u_techo_par": self.techo_par, "u_techo_y": self.techo_y,
            "u_ssr_on": 1.0 if SSR else 0.0, "u_mojado": float(e.get("mojado", 0.0)),
            "u_suelo_par": self.suelo_par,
            "u_suelo_y": (self.suelo_y[0], self.suelo_y[1], self.suelo_y[2] * float(e.get("oclusion", 1.0))),
            "_luz_color": _lin(e["luz_color"]).astype("f4"),
        }
        self.tex_sombra.use(3)
        self.samp_sombra_d.use(12)
        for i, t in enumerate(self.tex_gi):
            t.use(13 + i)
        self.tex_techo.use(16)
        self.tex_suelo.use(4)
        self.tex_relieve.use(7)
        self.tex_vol.use(8)
        self.tex_ruido.use(9)
        nubes_vol = NUBES_VOL and L["u_cobertura"] > 0.0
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
        if nubes_vol:
            # nubes volumetricas a media resolucion, solo donde se ve el cielo (el cielo las compone despues)
            self.fbo_nubes.use()
            ctx.disable(moderngl.DEPTH_TEST)
            self.tex_prof.use(11)
            self._comunes(self.p_nubes, e, L)
            self._u(self.p_nubes, "u_prof", 11)
            self._u(self.p_nubes, "u_div", NUBES_DIV)
            self._matriz(self.p_nubes, "u_inv_vp", np.linalg.inv(np.asarray(e["vp"], dtype="f8")))
            self.vao_nubes.render(moderngl.TRIANGLE_STRIP)
            ctx.enable(moderngl.DEPTH_TEST)
        self.tex_nubes.use(10)
        ssr = SSR and L["u_pbr"] > 0.5
        if ssr:
            self.fbo_glimpiar.clear(0.0, 0.0, 0.0, 0.0)
        fm = self.fbo_mundo if ssr else self.fbo_hdr
        fm.use()
        mats = np.zeros((4, 4, 4), dtype="f4")
        pars = np.zeros((4, 4), dtype="f4")
        for i in range(ncsm):
            mats[i] = self.csm[i][0].T            # column-major para GLSL
            pars[i] = self.csm[i][1]
        for p in self.mundo:
            self._comunes(p, e, L)
            self._u(p, "u_csm", mats)
            self._u(p, "u_csm_par", pars)
        self._u(self.p_caja, "u_vm", 0.0)
        ctx.depth_func = "<="
        fm.depth_mask = False
        if self.vao_est is not None:
            self.vao_est.render(moderngl.TRIANGLES)
        for r, n in lotes:
            r["vao"].render(moderngl.TRIANGLES, instances=n)
        for vao, _, n in est:
            vao.render(moderngl.TRIANGLES, instances=n)
        fm.depth_mask = True
        ctx.depth_func = "<"
        if veg:
            # vegetacion menuda: sin sombra propia ni pre-pasada (escribe su profundidad aqui)
            self._u(self.p_caja, "u_ondear", 1.0)
            self._u(self.p_caja, "u_hierba_r", HIERBA_R)
            for vao, _, n in veg:
                vao.render(moderngl.TRIANGLES, instances=n)
            self._u(self.p_caja, "u_ondear", 0.0)
        self._instancias(self.buf_part, self.vao_part, e.get("opacas"))
        self.fbo_hdr.use()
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
        self._u(pc, "u_nubes_tex", 10)
        self._u(pc, "u_nubes_vol", 1.0 if nubes_vol else 0.0)
        self.tex_ruido.use(6)
        ctx.depth_func = "<="
        self.fbo_hdr.depth_mask = False
        self.vao_cielo.render(moderngl.TRIANGLE_STRIP)
        ctx.depth_func = "<"
        if ssr:
            self._ssr(e)
        tr = e.get("transparentes")
        if tr is not None and len(tr) and tr.shape[1] == 16:
            self._particulas_hd(e, L, tr, dia)
        elif tr is not None and len(tr):
            ctx.enable(moderngl.BLEND)
            ctx.blend_func = moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA
            self._instancias(self.buf_trans, self.vao_trans, tr)
            ctx.disable(moderngl.BLEND)
        else:
            self._particulas_hd(e, L, None, dia)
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
        pt = self.p_tono
        fuerza = float(e.get("bloom", 0.3))
        if BLOOM:
            self._bloom_fisico()
            self.bloom_f[0][1].use(5)
            self.bloom_f[3][1].use(6)
            self.tex_sucio.use(7)
            self._u(pt, "u_b1", 5)
            self._u(pt, "u_b2", 6)
            self._u(pt, "u_sucio", 7)
            # el nivel 0 acumula los 6 niveles: se normaliza a promedio
            self._pantalla(self.fbo, pt, self.vao_tono, self.tex_hdr, fisico=1.0, norma=1.0 / len(self.bloom_f),
                           bloom=BLOOM_FUERZA * fuerza / 0.3, sucio_k=BLOOM_SUCIO * 0.06 / BLOOM_FUERZA,
                           exposicion=float(e.get("exposicion", 1.0)))
            return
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
        for i, (_, a, _, _, _) in enumerate(self.bloom):
            a.use(5 + i)
            self._u(pt, "u_b%d" % (i + 1), 5 + i)
        self._pantalla(self.fbo, pt, self.vao_tono, self.tex_hdr, fisico=0.0,
                       bloom=fuerza, exposicion=float(e.get("exposicion", 1.0)))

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
