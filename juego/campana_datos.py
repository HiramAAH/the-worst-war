"""Historia de la campana "Hijo del Cerro": 50 misiones en 5 actos.

Mateo Santiago, mixteco de San Isidro del Cerro (Oaxaca), deja a su madre, a su esposa Lucia, a su hija
Itzel y a su hermano Tomas para entrar al ejercito. De pelon a Murcielago.
Todos los personajes, grupos armados y carteles son ficticios.
"""


def G(tag, n, en, rol="guardian", fac="cartel", **kw):
    return dict(tag=tag, n=n, en=en, rol=rol, fac=fac, **kw)


def F(tipo, texto="", **kw):
    return dict(tipo=tipo, texto=texto, **kw)


# clave: (nombre en subtitulos, color, clase de soldado o "radio")
PERSONAJES = {
    "mateo": ("Mateo", (240, 205, 90), "fusilero"),
    "ramirez": ("Sgto. Ramírez", (150, 215, 120), "comandante"),
    "chapulin": ("Chapulín", (120, 200, 235), "fusilero"),
    "aguilar": ("Tte. Aguilar", (205, 170, 245), "comandante"),
    "sombra": ("Cap. Villaseñor", (175, 185, 200), "comandante"),
    "rocio": ("Sgto. Rocío Méndez", (245, 150, 175), "medico"),
    "medico": ("Cabo Uribe", (230, 230, 230), "medico"),
    "radio": ("Centauro", (185, 190, 180), "radio"),
    "piloto": ("Águila 3", (185, 190, 180), "radio"),
    "lucia": ("Lucía", (255, 185, 140), "civil"),
    "mama": ("Doña Esperanza", (235, 205, 165), "civil"),
    "itzel": ("Itzel", (255, 225, 120), "civil"),
    "tomas": ("Tomás", (150, 225, 200), "civil"),
    "severiano": ("Don Severiano", (215, 200, 170), "civil"),
    "maestra": ("Maestra Ofelia", (215, 200, 170), "civil"),
    "xochitl": ("Comandanta Xóchitl", (225, 130, 110), "civil"),
    "ernesto": ("Comandante Ernesto", (230, 95, 85), "civil"),
    "cuervo": ("El Cuervo", (240, 120, 90), "civil"),
    "profe": ("El Profe", (240, 120, 90), "civil"),
    "patrona": ("La Patrona", (240, 120, 90), "civil"),
    "contador": ("El Contador", (240, 120, 90), "civil"),
    "tecolote": ("El Tecolote", (245, 105, 75), "civil"),
    "salas": ("El Güero Salas", (240, 120, 90), "civil"),
    "sicario": ("Sicario", (240, 120, 90), "civil"),
    "halcon": ("Halcón (radio)", (240, 140, 100), "radio"),
    "periodista": ("Andrea Ríos", (210, 210, 255), "civil"),
}

ACTOS = [
    dict(titulo="ACTO I · EL PELÓN", rango="Soldado", exp="Novato",
         desc="San Isidro del Cerro se queda atrás. Adiestramiento y primeros patrullajes en la sierra de Guerrero."),
    dict(titulo="ACTO II · EL MONTE", rango="Soldado de primera", exp="Soldado de línea",
         desc="La selva de los Chimalapas. Una guerrilla dividida, una comunidad en medio y armas que llegan de fuera."),
    dict(titulo="ACTO III · LA TORRETA", rango="Cabo artillero", exp="Artillero",
         desc="Convoyes en la Frontera Chica, ciudades sitiadas y un puerto. Mateo detrás de la ametralladora."),
    dict(titulo="ACTO IV · LA HERIDA", rango="Sargento", exp="Veterano",
         desc="La guerra entra a la familia. Tomás, el Chapulín, Itzel. Y la selección para las fuerzas especiales."),
    dict(titulo="ACTO V · MURCIÉLAGOS", rango="Murciélago", exp="Fuerzas especiales",
         desc="Saltos nocturnos, capturas de alto valor y misiones de las que no se espera volver."),
]

GEO = {
    "oaxaca": (-97.6, 17.4), "cuartel": (-98.2, 19.0), "barranca": (-100.4, 17.7), "sierra": (-107.0, 25.6),
    "selva": (-94.6, 16.9), "carretera": (-99.0, 26.1), "ciudad": (-103.35, 20.67), "colonia": (-107.39, 24.8),
    "pista": (-101.8, 18.4), "puerto": (-102.2, 17.96), "pueblo": (-110.94, 31.33), "rancho": (-106.6, 26.1),
}

M = []


def mision(**kw):
    kw.setdefault("geo", GEO.get(kw["mapa"], (-100.0, 20.0)))
    M.append(kw)


# ======================================================================================== ACTO I
mision(
    titulo="Adiós, San Isidro", lugar="San Isidro del Cerro, Mixteca Alta, Oaxaca", fecha="2 de marzo de 2018",
    mapa="oaxaca", hora="amanecer", inicio="casa_familia", mirar="plaza", aliados={},
    armas=["manos"], casco=False,
    civiles=[dict(clave="mama", en="casa_familia", estilo="anciana"),
             dict(clave="lucia", en="casa_familia", estilo="mujer"),
             dict(clave="itzel", en="casa_familia", estilo="nino", escala=0.62),
             dict(clave="tomas", en="plaza", estilo="hombre"),
             dict(nombre="Vecino", en="mercado", n=5, estilo="hombre", exacto=False),
             dict(nombre="Vecina", en="iglesia", n=4, estilo="mujer", exacto=False)],
    briefing=("La cosecha de café se perdió dos años seguidos. Itzel tiene asma y el centro de salud queda a cuatro "
              "horas. Mateo Santiago, 22 años, firmó su alta en el ejército: sueldo fijo, servicio médico y la "
              "promesa de volver. El autobús a la zona militar sale a las siete. Despídete de tu familia."),
    fases=[
        F("hablar", "Habla con tu mamá", con="mama", charla=[
            ("mama", "Ya te planché la camisa, mijo. La blanca, la de las fiestas."),
            ("mateo", "Mamá, no llore. Le voy a mandar dinero cada quincena."),
            ("mama", "No es el dinero, Mateo. Tu papá también dijo que volvía... y se lo tragó el desierto."),
            ("mama", "Lleva esto. Es la medalla de San Isidro. Que te cuide donde yo no alcanzo."),
        ]),
        F("hablar", "Despídete de Lucía", con="lucia", charla=[
            ("lucia", "Itzel no quiso dormir. Dice que si se duerme, te vas."),
            ("mateo", "Son tres años, Lucía. Con lo del ejército la llevamos al especialista en Oaxaca."),
            ("lucia", "Ya sé por qué lo haces. Nomás prométeme que no te vas a volver otro."),
            ("mateo", "Te lo prometo. Voy a ser el mismo que cortaba café contigo."),
        ]),
        F("hablar", "Despídete de Itzel", con="itzel", charla=[
            ("itzel", "Papá, ¿los soldados tienen miedo?"),
            ("mateo", "Los buenos sí, mi niña. Por eso se cuidan."),
            ("itzel", "Entonces ten mucho miedo, para que regreses."),
        ]),
        F("hablar", "Busca a Tomás en la plaza", con="tomas", charla=[
            ("tomas", "¿Ya te vas con los verdes? Yo me voy al norte en cuanto junte para el coyote."),
            ("mateo", "Tú te quedas, Tomás. Alguien tiene que cuidar a mamá y a mis muchachas."),
            ("tomas", "¿Con qué? Aquí no hay nada, carnal. Unos güeros de Guerrero pagan bien por cuidar camionetas..."),
            ("mateo", "Ni lo digas. Esa gente no paga, cobra. Prométeme que no."),
            ("tomas", "...Ya. Vete, que se te va el camión."),
        ]),
        F("ir", "Toma el autobús en la entrada del pueblo", en="entrada", dlg=[
            ("mateo", "(Mixteca Alta. Si me dicen que me olvide de este cerro, no voy a poder.)"),
        ]),
    ],
    despues=dict(titulo="En el autobús", texto=(
        "Seis horas de curvas. Mateo no durmió: en la bolsa de la camisa llevaba un dibujo de Itzel, un soldado "
        "con un corazón enorme y unas letras chuecas: «PAPÁ REGRESA». A su lado, un muchacho flaco de Veracruz "
        "no paraba de hablar. Se llamaba Efraín Jiménez, pero todos le iban a decir el Chapulín.")),
)

mision(
    titulo="Pelones", lugar="Centro de Adiestramiento Militar, Puebla", fecha="5 de marzo de 2018",
    mapa="cuartel", hora="dia", inicio="plaza_armas", mirar="linea_tiro", aliados={}, armas=["rifle", "pistola"],
    casco=False, frag=0, gas=0,
    civiles=[dict(clave="ramirez", en="linea_tiro", estilo="militar"),
             dict(clave="chapulin", en="armeria", estilo="militar")],
    briefing=("Corte de pelo, uniforme y gritos. El Sargento Primero Abundio Ramírez, veinte años de servicio en "
              "la sierra, recibe a los reclutas. Hoy aprendes lo básico: recoger tu arma y acertar en el campo de "
              "tiro. Apunta con clic derecho, dispara con clic izquierdo, recarga con R."),
    fases=[
        F("ir", "Preséntate en la armería", en="armeria", dlg=[
            ("ramirez", "¡Pelones! ¡Aquí no hay mamás! ¡Hay un fusil, hay un sargento y hay una patria!"),
            ("chapulin", "Psst, paisano. ¿Tú también te viniste por el servicio médico? Yo por la comida."),
        ]),
        F("ir", "Ve a la línea de tiro", en="linea_tiro", dlg=[
            ("ramirez", "Santiago, Oaxaca, ¿verdad? Los de la Mixteca son tercos. Eso sirve aquí."),
        ]),
        F("tiro", "Derriba todos los blancos (clic derecho para apuntar)", n=8, limite=150,
          fallo_tiempo="El sargento te manda a repetir: demasiado lento.", dlg=[
              ("ramirez", "Respira. Apunta. Aprieta, no jales. Ocho blancos, dos minutos y medio."),
          ], fin_dlg=[("ramirez", "Nada mal para un cafetalero. Mañana, pista de obstáculos.")]),
    ],
    despues=dict(titulo="Carta de Lucía", texto=(
        "«Mateo: aquí todo bien. Tu mamá le reza a San Isidro dos veces al día, una por ti y otra por el café. "
        "Itzel ya sabe escribir su nombre y lo escribe en todos lados, hasta en la pared. Tomás anda raro, sale "
        "de noche. Cuídate mucho. Te extrañamos en la mesa. — Lucía»")),
)

mision(
    titulo="Lodo y fuego", lugar="Centro de Adiestramiento Militar, Puebla", fecha="22 de abril de 2018",
    mapa="cuartel", hora="tarde", inicio="pista_inicio", mirar="pista_fin", aliados={}, armas=["rifle", "pistola"],
    casco=False, frag=4, gas=0,
    civiles=[dict(clave="ramirez", en="pista_inicio", estilo="militar"),
             dict(clave="chapulin", en="campo_granadas", estilo="militar")],
    briefing=("Pista de obstáculos contra reloj y práctica de granadas. Ramírez no perdona: el que no termina a "
              "tiempo, repite de noche. Corre con Shift; lanza granadas de fragmentación con G."),
    fases=[
        F("pista", "Recorre la pista de obstáculos (Shift para correr)", limite=170,
          fallo_tiempo="Demasiado lento. Ramírez te manda a repetir la pista.", dlg=[
              ("ramirez", "¡Pista completa! ¡Al que llegue último le toca lavar las letrinas!"),
          ], fin_dlg=[("chapulin", "¡Ya llegó el oaxaqueño! ¡Yo llegué último, como siempre!")]),
        F("ir", "Ve al campo de granadas", en="campo_granadas"),
        F("tiro", "Elimina los blancos con granadas [G]", en="campo_granadas", n=5, dlg=[
            ("ramirez", "Quitas el seguro, cuentas dos y lanzas. La granada no tiene amigos, Santiago."),
        ], fin_dlg=[("ramirez", "Bien. Ahora sí pareces soldado. Aunque sigues oliendo a café.")]),
    ],
    despues=dict(titulo="Llamada desde la caseta del cuartel", texto=(
        "Cinco minutos de teléfono a la semana. «¿Papá? ¿Ya disparaste?» «Nomás a unos cartones, mi niña.» "
        "Lucía le contó que Tomás compró unos tenis nuevos, caros, y no quiso decir con qué dinero. Mateo colgó "
        "con un nudo en el estómago que no le quitó ni la carrera de la mañana.")),
)

mision(
    titulo="Casa por casa", lugar="Aldea de práctica, Puebla", fecha="30 de junio de 2018",
    mapa="cuartel", hora="noche", inicio="aldea_practica", mirar="aldea_practica", aliados={},
    armas=["rifle", "pistola"], casco=True, frag=1, gas=1,
    civiles=[dict(clave="ramirez", en="aldea_practica", estilo="militar"),
             dict(clave="chapulin", en="plaza_armas", estilo="militar")],
    briefing=("Ejercicio nocturno de combate en zonas urbanas. Las casas de la aldea de práctica tienen blancos en "
              "su interior. Entra, limpia cuarto por cuarto y no te quedes en la puerta: la puerta es el embudo "
              "de la muerte. Usa la linterna (L). Después, la jura de bandera."),
    fases=[
        F("tiro", "Limpia la aldea de práctica: blancos dentro de las casas", lista="dianas_aldea", limite=240,
          fallo_tiempo="Te tardaste demasiado. En una casa de verdad ya estarías muerto.", dlg=[
              ("ramirez", "Cuarto por cuarto. Esquina, centro, esquina. ¡Y apaga esa cara de susto!"),
          ]),
        F("ir", "Preséntate en la plaza de armas para la jura de bandera", en="plaza_armas", dlg=[
            ("ramirez", "Mañana juran bandera. Llamen a sus familias. Algunos no van a volver a casa, y es mejor que lo sepan desde hoy."),
        ], fin_dlg=[
            ("chapulin", "¿Qué vas a hacer con tu primer sueldo completo, oaxaqueño?"),
            ("mateo", "Un inhalador bueno para mi hija. Y unas botas para mi mamá."),
            ("chapulin", "Yo me voy a comprar un sombrero de charro. Para el día que me case. Si alguna me pela."),
        ]),
    ],
    despues=dict(titulo="Jura de bandera", texto=(
        "Lucía vino con Itzel en dos autobuses y un taxi. Doña Esperanza no pudo, la rodilla. Itzel se quedó "
        "dormida en el regazo de Mateo después de la ceremonia, con la boina de su papá puesta. "
        "Esa noche llegó la orden: el pelotón de Ramírez sale a la sierra de Guerrero.")),
)

mision(
    titulo="El primer topón", lugar="La Barranca del Tigre, Guerrero", fecha="14 de agosto de 2018",
    mapa="barranca", hora="tarde", inicio="puesto", mirar="camino",
    aliados=dict(nombres=["ramirez", "chapulin"], n=4),
    grupos=[G("emboscada", 7, "camino", "rondador", "gavilla")],
    briefing=("Primer patrullaje real. La gente de Los Amates denunció hombres armados en el camino. En la sierra "
              "le dicen «topón» al encuentro de frente con una gavilla armada: nadie lo planea, todos lo temen. "
              "Patrulla el camino con el sargento Ramírez y llega al pueblo. Q: ordena a la escuadra seguirte."),
    fases=[
        F("ir", "Patrulla el camino de terracería", en="camino", dlg=[
            ("ramirez", "Abran distancia. Cinco metros entre cada uno. Si nos tiran, al suelo y a la cuneta."),
            ("chapulin", "Hace un calor de los mil demonios..."),
        ]),
        F("eliminar", "¡TOPÓN! Repele la agresión", tag="emboscada", minimo=0.85, dlg=[
            ("ramirez", "¡Topón, topón! ¡Contacto a la derecha! ¡Cúbranse!"),
            ("mateo", "(Me tiembla todo. Respira. Apunta. Aprieta, no jales.)"),
        ], fin_dlg=[
            ("ramirez", "¿Todos completos? ¡Repórtense!"),
            ("chapulin", "Completo... creo que me hice del baño, pero completo."),
            ("ramirez", "Santiago, buen trabajo. Hoy dejaste de ser pelón."),
        ]),
        F("ir", "Llega a Los Amates", en="los_amates"),
    ],
    despues=dict(titulo="Diario de Mateo", texto=(
        "«Hoy disparé contra alguien de verdad. No sé si le di. Ramírez dice que no se cuenta, que se reza. "
        "Me acordé de mi papá cruzando el desierto. Él tampoco sabía a qué iba. "
        "Esta noche no voy a poder dormir. El Chapulín ya ronca.»")),
)

mision(
    titulo="Noche en Los Amates", lugar="Los Amates, Guerrero", fecha="15 de agosto de 2018", mapa="barranca",
    hora="noche", inicio="iglesia", mirar="amapola", aliados=dict(nombres=["ramirez", "chapulin"], n=5),
    civiles=[dict(nombre="Vecino", en="los_amates", n=4, estilo="hombre", exacto=False, tag="pueblo"),
             dict(nombre="Vecina", en="iglesia", n=3, estilo="mujer", exacto=False, tag="pueblo")],
    briefing=("La gavilla regresó por sus muertos y por venganza. El pueblo se refugió en la iglesia. Resiste hasta "
              "que llegue el apoyo de la base. Si cae la iglesia, cae el pueblo."),
    fases=[
        F("dialogo", "Prepara la defensa", dlg=[
            ("ramirez", "Los halcones ya cantaron. Van a venir de la amapola y del camino."),
            ("ramirez", "Santiago, al campanario no: la torre es un imán de balas. Abajo, en el atrio."),
        ]),
        F("defender", "Defiende la iglesia hasta que llegue el apoyo", en="iglesia", tiempo=150,
          oleadas=dict(desde=["amapola", "camino", "aserradero"], n=4, cada=22, fac="gavilla"), proteger="pueblo",
          fallo="La gavilla masacró a la gente del pueblo.",
          fin_dlg=[("radio", "Centauro a Halcón Uno, apoyo a dos minutos. Aguanten."),
                   ("ramirez", "Ya se van. Les dolió."),
                   ("mateo", "Sargento... había un niño con ellos. Con un radio. No tendría ni trece años.")]),
    ],
    despues=dict(titulo="Carta de Mateo a Lucía", texto=(
        "«Lucía: aquí la gente es como la de San Isidro. Siembran, rezan y tienen miedo. Hoy vi a un niño que "
        "trabajaba de halcón para la gavilla. Me acordé de Tomás. Dile que le mando saludos, que estudie. "
        "Dile que yo le pago la prepa. Dile lo que sea, pero que no se meta.»")),
)

mision(
    titulo="Flores rojas", lugar="La Barranca del Tigre, Guerrero", fecha="2 de septiembre de 2018",
    mapa="barranca", hora="manana", inicio="puesto", mirar="amapola", aliados=dict(nombres=["ramirez", "chapulin"], n=5),
    grupos=[G("plantio", 6, "amapola", "rondador", "gavilla"), G("aserradero", 6, "aserradero", "guardian", "gavilla")],
    briefing=("Erradicación de plantíos y del aserradero que la gavilla usa como centro de acopio. "
              "Coloca cargas en el plantío y en el aserradero. Hay campesinos obligados a trabajar: no son el objetivo."),
    fases=[
        F("eliminar", "Asegura el plantío de amapola", tag="plantio", minimo=0.85),
        F("destruir", "Coloca cargas en el plantío y en el aserradero", claves=["amapola", "aserradero"],
          spawn=[G("refuerzo", 4, "cueva", "cazador", "gavilla")], dlg=[
              ("ramirez", "El aserradero es su bodega. Cárgalo y que se vea el humo desde Chilpancingo."),
          ], fin_dlg=[("chapulin", "Se me hace que hasta el diablo vio ese humo."),
                      ("ramirez", "Bien hecho. Ahora prepárense: vamos a tener respuesta.")]),
    ],
    despues=dict(titulo="Llamada", texto=(
        "Doña Esperanza contestó el teléfono de la tienda. «Mijo, Tomás se fue con unos muchachos a Guerrero. "
        "Dice que es trabajo de albañil.» Mateo miró el humo que todavía subía del aserradero. "
        "«¿A qué parte de Guerrero, mamá?» «No me dijo.»")),
)

mision(
    titulo="Pájaro caído", lugar="La Barranca del Tigre, Guerrero", fecha="19 de septiembre de 2018",
    mapa="barranca", hora="amanecer", inicio="puesto", mirar="helicoptero_caido",
    aliados=dict(nombres=["ramirez", "chapulin"], n=5),
    grupos=[G("caido", 8, "helicoptero_caido", "rondador", "gavilla",
              rehenes=dict(n=2, nombres=["Tte. Piloto Correa", "Sgto. Tec. Lima"], estilo="soldado"))],
    briefing=("Un helicóptero del ejército fue derribado sobre la barranca. Dos tripulantes sobrevivieron y la "
              "gavilla ya los rodea. Llega primero, libéralos y llévalos al mirador para la extracción."),
    fases=[
        F("ir", "Llega al sitio del derribo", en="helicoptero_caido", dlg=[
            ("radio", "Halcón Uno, la tripulación de Águila 5 está viva. Repito: viva. Rodeados."),
            ("ramirez", "¡A paso veloz! ¡Nadie se queda atrás en mi pelotón!"),
        ]),
        F("eliminar", "Elimina a la gavilla alrededor del helicóptero", tag="caido", minimo=0.85),
        F("rescatar", "Libera a los tripulantes (mantén E)"),
        F("extraer", "Escolta a los tripulantes al mirador", en="mirador",
          spawn=[G("persecucion", 6, "barranca", "cazador", "gavilla")],
          dlg=[("piloto", "Águila 3 en camino al mirador. Llévenlos ahí."),
               ("chapulin", "¡Vienen más por la barranca!")],
          fin_dlg=[("ramirez", "Perdimos a Vázquez en la subida. Diecinueve años. Recen por él esta noche.")]),
    ],
    despues=dict(titulo="Diario de Mateo", texto=(
        "«Vázquez era de Tlaxcala. Le gustaba cantar. Ramírez guardó su placa en la bolsa del pecho y no dijo "
        "nada en toda la noche. Yo tampoco. Pienso en Itzel. Pienso que el que tiene miedo regresa, "
        "como ella dice. Hoy tuve mucho miedo.»")),
)

mision(
    titulo="El laboratorio del arroyo", lugar="Sierra de Sinaloa", fecha="10 de noviembre de 2018",
    mapa="sierra", hora="atardecer", inicio="base", mirar="vado", aliados=dict(nombres=["ramirez", "chapulin"], n=6),
    grupos=[G("vado", 7, "vado", "rondador", "gavilla"), G("lab", 9, "laboratorio", "guardian", "cartel")],
    briefing=("El pelotón fue movido a la sierra de Sinaloa. Inteligencia ubicó un laboratorio de metanfetamina "
              "junto al arroyo. Cruza el vado, donde seguro hay vigilancia, y destruye el laboratorio."),
    fases=[
        F("ir", "Avanza hacia el vado", en="vado", dlg=[
            ("ramirez", "Esta sierra no es Guerrero. Aquí los gavilleros traen radios mejores que los nuestros."),
        ]),
        F("eliminar", "¡Topón en el vado! Despeja el cruce", tag="vado", minimo=0.85),
        F("eliminar", "Asalta el laboratorio", tag="lab", minimo=0.8),
        F("destruir", "Coloca cargas en el laboratorio", claves=["laboratorio"],
          fin_dlg=[("chapulin", "Ese olor no se me va a quitar en una semana.")]),
    ],
    despues=dict(titulo="Navidad lejos", texto=(
        "Diciembre en el cuartel de Culiacán. Hubo tamales y un ponche aguado. Lucía mandó una foto: Itzel "
        "junto al nacimiento, flaquita, con su inhalador nuevo en la mano. Atrás, Doña Esperanza, más vieja. "
        "Tomás no aparecía en la foto. «Llegó el 24 en la noche, en una camioneta. Le dio dinero a tu mamá. "
        "Tu mamá no lo quiso agarrar.»")),
)

mision(
    titulo="La cueva de los maestros", lugar="La Barranca del Tigre, Guerrero", fecha="28 de enero de 2019",
    mapa="barranca", hora="noche", inicio="puesto", mirar="cueva", aliados=dict(nombres=["ramirez", "chapulin"], n=6),
    grupos=[G("cueva", 10, "cueva", "guardian", "gavilla",
              rehenes=dict(n=3, nombres=["Maestra Ofelia", "Profr. Daniel", "Profr. Hugo"], estilo="mujer")),
            G("patrulla", 5, "barranca", "rondador", "gavilla")],
    briefing=("La gavilla de El Profe secuestró a tres maestros rurales que se negaron a pagar cuota. Los tienen en "
              "la cueva de la barranca. Entra de noche, libéralos y tráelos de vuelta al puesto. "
              "Es tu última misión como novato: Ramírez te observa."),
    fases=[
        F("ir", "Acércate a la cueva sin ser visto", en="barranca", dlg=[
            ("ramirez", "Despacio. Si nos escuchan, matan a los maestros primero."),
        ]),
        F("eliminar", "Neutraliza a los guardias de la cueva", tag="cueva", minimo=0.8),
        F("rescatar", "Libera a los maestros (mantén E)"),
        F("extraer", "Lleva a los maestros al puesto", en="puesto", heli=False,
          spawn=[G("contra", 5, "vado", "cazador", "gavilla")],
          fin_dlg=[("maestra", "Usted habla como mi abuela, joven. ¿De dónde es?"),
                   ("mateo", "De San Isidro del Cerro, maestra. Mixteca Alta."),
                   ("maestra", "Que Dios se lo pague a su mamá, por haberlo criado así."),
                   ("ramirez", "Santiago. Ya no eres un pelón. Te ascendieron: soldado de primera.")]),
    ],
    despues=dict(titulo="Fin del primer año", texto=(
        "Diez meses de servicio. Mateo mandó cada quincena completa a San Isidro. Itzel entró a primero de "
        "primaria. El Chapulín le enseñó a jugar dominó y le ganó tres sueldos. Ramírez lo mandó llamar: "
        "«Nos vamos al sureste. A la selva. Hay una guerrilla que se partió en dos, y un cártel metiéndose en "
        "medio. Allá vas a necesitar algo más que puntería, Santiago. Vas a necesitar tu idioma.»")),
)

# ======================================================================================== ACTO II
mision(
    titulo="La base avanzada", lugar="Selva de los Chimalapas, Oaxaca–Chiapas", fecha="3 de marzo de 2019",
    mapa="selva", hora="niebla", inicio=dict(tipo="helicoptero", en="claro"), mirar="base_fob",
    aliados=dict(nombres=["ramirez", "chapulin"], n=6),
    grupos=[G("monte", 6, "vado", "rondador", "ejlnz")],
    briefing=("Los Chimalapas: la selva más grande de Oaxaca. El Ejército Justiciero de Liberación Nacional del "
              "Zempoaltépetl (EJLNZ) se levantó hace años por las tierras comunales. Ahora está dividido: una "
              "facción quiere negociar; la otra, del Comandante Ernesto, recibe armas de un cártel. "
              "Llega a la base avanzada y patrulla hasta el vado."),
    fases=[
        F("ir", "Llega a la base avanzada", en="base_fob", dlg=[
            ("piloto", "Águila 3, los dejo en el claro. No puedo bajar más con esta niebla."),
            ("ramirez", "Bienvenidos al monte. Aquí la selva también dispara."),
        ]),
        F("ir", "Patrulla hasta el vado", en="vado"),
        F("eliminar", "¡Contacto! Insurgentes en el vado", tag="monte", minimo=0.7, dlg=[
            ("chapulin", "¡Traen paliacate rojo! ¡Son del EJLNZ!"),
        ], fin_dlg=[("ramirez", "Se replegaron. No querían pelea, querían vernos la cara."),
                    ("mateo", "Sargento, uno gritó algo en una lengua... parecido al mixteco. Dijo «váyanse de aquí».")]),
    ],
    despues=dict(titulo="Diario de Mateo", texto=(
        "«Los que nos tiraron hoy hablan una lengua hermana de la mía. Sus abuelos sembraban como los míos. "
        "Ramírez me dijo: «Tú no escogiste el bando, Santiago. Escogiste el uniforme. El bando lo escoges "
        "cada día con lo que haces.» No entendí del todo. Creo que lo voy a entender aquí.»")),
)

mision(
    titulo="La comunidad", lugar="Selva de los Chimalapas", fecha="11 de marzo de 2019", mapa="selva", hora="manana",
    inicio="base_fob", mirar="comunidad", aliados=dict(nombres=["ramirez", "chapulin"], n=6),
    civiles=[dict(clave="severiano", en="comunidad", estilo="hombre"),
             dict(nombre="Comunero", en="comunidad", n=4, estilo="hombre", exacto=False, tag="comunidad"),
             dict(nombre="Comunera", en="comunidad", n=4, estilo="mujer", exacto=False, tag="comunidad")],
    briefing=("La comunidad de Santa Rosa está entre dos fuegos. El ejército necesita su confianza; la facción de "
              "Ernesto, su silencio. Ramírez te pide hablar con el principal, Don Severiano: tú entiendes su "
              "forma de hablar mejor que nadie en el pelotón."),
    fases=[
        F("ir", "Ve a la comunidad", en="comunidad"),
        F("hablar", "Habla con Don Severiano", con="severiano", charla=[
            ("severiano", "Otro uniforme. Los de paliacate dicen que nos defienden. Ustedes dicen lo mismo."),
            ("mateo", "Soy de la Mixteca, abuelo. Mi mamá teje en telar de cintura como las señoras de aquí."),
            ("severiano", "...Entonces sabes que el monte no es de nadie. Es de todos los que lo cuidan."),
            ("severiano", "Ernesto ya no es el que era. Trae gente de fuera, con camionetas. Esos no cuidan nada."),
        ]),
        F("defender", "¡Ataque! Protege a la comunidad", en="comunidad", tiempo=110,
          oleadas=dict(desde=["campamento", "milpa", "ruinas"], n=4, cada=20, fac="ejlnz"), proteger="comunidad",
          fallo="La comunidad fue arrasada.",
          dlg=[("ramirez", "¡Vienen por la milpa! ¡La gente adentro de la escuela, rápido!")],
          fin_dlg=[("severiano", "Vinieron a castigarnos por hablar contigo, muchacho."),
                   ("mateo", "Perdóneme, abuelo."),
                   ("severiano", "No pidas perdón. Quédate. Eso pido.")]),
    ],
    despues=dict(titulo="Carta de Lucía", texto=(
        "«Mateo: Itzel tuvo una crisis fuerte y la llevamos a Tlaxiaco. Ya está bien. Con el seguro del ejército "
        "no pagamos nada; la enfermera dijo que hace dos años se hubiera muerto. Ya ves que sí valió la pena. "
        "Tomás manda dinero cada mes. No sé de dónde. Tu mamá lo guarda en una lata y no lo toca.»")),
)

mision(
    titulo="Voces en el río", lugar="Selva de los Chimalapas", fecha="2 de abril de 2019", mapa="selva", hora="tarde",
    inicio="base_fob", mirar="puente", aliados=dict(nombres=["chapulin"], n=5),
    grupos=[G("puente", 7, "puente", "guardian", "ejlnz"), G("rio", 5, "vado", "rondador", "ejlnz")],
    briefing=("Interceptamos transmisiones de radio entre la facción de Ernesto y gente de fuera. El repetidor "
              "está junto al vado. Toma el puente, recupera la radio y los cuadernos de claves."),
    fases=[
        F("eliminar", "Toma el puente", tag="puente", minimo=0.8, dlg=[
            ("chapulin", "Ramírez se quedó en la base con fiebre. Hoy mandas tú, oaxaqueño. No me hagas quedar mal."),
        ]),
        F("recoger", "Recupera la radio y los cuadernos de claves", claves=["vado", "puente"], objeto="radio y claves",
          fin_dlg=[("radio", "Centauro: la voz del otro lado habla con acento del norte. No es guerrilla, Halcón Uno.")]),
        F("ir", "Regresa a la base avanzada", en="base_fob"),
    ],
    despues=dict(titulo="La grabación", texto=(
        "En la radio había una conversación: «Ya llegó lo del Alacrán. Cuarenta cuernos y dos lanzacohetes. Que "
        "Ernesto mande la lista de los que están con Xóchitl.» Ramírez escuchó tres veces. "
        "«El Cártel del Alacrán está armando a una guerrilla para que le cuide la ruta. Y Xóchitl está marcada.»")),
)

mision(
    titulo="Las ruinas", lugar="Selva de los Chimalapas", fecha="20 de abril de 2019", mapa="selva", hora="niebla",
    inicio="base_fob", mirar="ruinas", aliados=dict(nombres=["ramirez", "chapulin"], n=7),
    grupos=[G("ruinas", 12, "ruinas", "guardian", "ejlnz"), G("monte", 5, "cerro", "rondador", "ejlnz")],
    briefing=("La facción de Ernesto usa unas ruinas prehispánicas como puesto de mando. Ahí deben estar las "
              "listas de comuneros marcados. Asalta las ruinas en la niebla y recupera los documentos."),
    fases=[
        F("eliminar", "Asalta las ruinas", tag="ruinas", minimo=0.85, dlg=[
            ("ramirez", "Estas piedras tienen mil años. Que no sea por nosotros que se caigan."),
        ]),
        F("recoger", "Recupera los documentos del puesto de mando", claves=["ruinas"], objeto="documentos",
          fin_dlg=[("mateo", "Sargento... aquí está el nombre de Don Severiano. Y de la Comandanta Xóchitl."),
                   ("ramirez", "Entonces ya sabemos a quién van a matar. Y ya sabemos a quién hay que proteger.")]),
    ],
    despues=dict(titulo="Diario de Mateo", texto=(
        "«Encontramos un cuaderno de un muchacho del EJLNZ. Escribía poemas. Uno decía: «Mi abuelo sembró maíz, "
        "mi padre sembró maíz, yo siembro balas porque ya no nos dejan sembrar.» Lo guardé. No sé si debía. "
        "Le escribí a Tomás. Le dije que todos los que siembran balas cosechan lo mismo.»")),
)

mision(
    titulo="La avioneta del Alacrán", lugar="Pista clandestina, Chimalapas", fecha="9 de mayo de 2019", mapa="selva",
    hora="noche", inicio="cerro", mirar="pista", aliados=dict(nombres=["ramirez", "chapulin"], n=7),
    grupos=[G("pista", 10, "pista", "guardian", "cartel"), G("guerrilla", 6, "pista", "rondador", "ejlnz")],
    briefing=("Esta noche aterriza una avioneta del Cártel del Alacrán con armas para Ernesto. Destrúyela en la "
              "pista antes de que despegue y elimina a los sicarios. Es la primera vez que ves juntos a guerrilleros y "
              "sicarios: ya no hay duda de quién paga."),
    fases=[
        F("ir", "Acércate a la pista desde el cerro", en="cerro", radio=12),
        F("eliminar", "Ataca la pista", tags=["pista", "guerrilla"], minimo=0.75, dlg=[
            ("chapulin", "¡Ahí están los del norte! Camisas de marca y cuernos con oro. ¡Es el cártel!"),
        ]),
        F("destruir", "Coloca una carga en la avioneta", claves=["pista"],
          fin_dlg=[("ramirez", "Que el Alacrán sepa que en este monte manda la gente, no su dinero.")]),
    ],
    despues=dict(titulo="Llamada desde la base", texto=(
        "La señal en la selva iba y venía. «Papá, la maestra dice que los soldados matan gente. ¿Es cierto?» "
        "Mateo tardó en contestar. «A veces, mi niña. Y cada vez se nos muere algo adentro. Por eso hay que "
        "cuidar que sea la menos posible.» «¿Y a ti se te murió algo?» «Un poquito.»")),
)

mision(
    titulo="Comandanta Xóchitl", lugar="La cascada, Chimalapas", fecha="1 de junio de 2019", mapa="selva",
    hora="amanecer", inicio="base_fob", mirar="cascada", aliados=dict(nombres=["ramirez", "chapulin"], n=6),
    grupos=[G("traidores", 10, "cascada", "rondador", "ejlnz",
              rehenes=dict(n=1, nombres=["xochitl"], estilo="mujer"))],
    briefing=("La Comandanta Xóchitl, de la facción que quiere negociar, pidió una reunión secreta en la cascada. "
              "Los hombres de Ernesto llegaron primero y la tienen retenida. Libérala y llévala al claro: si "
              "muere, la guerra en el monte dura otros diez años."),
    fases=[
        F("ir", "Llega a la cascada", en="cascada", dlg=[
            ("radio", "Halcón Uno, la reunión fue descubierta. Hay disparos en la cascada."),
        ]),
        F("eliminar", "Elimina a los hombres de Ernesto", tag="traidores", minimo=0.8),
        F("rescatar", "Libera a la Comandanta Xóchitl (mantén E)"),
        F("extraer", "Llévala al claro para la extracción", en="claro",
          spawn=[G("caceria", 7, "campamento", "cazador", "ejlnz")],
          dlg=[("xochitl", "Ernesto vendió el monte. Yo no. Sácame de aquí y te doy los nombres de sus socios."),
               ("mateo", "Camine detrás de mí, comandanta. Agachada.")],
          fin_dlg=[("xochitl", "Soldado. ¿De dónde eres?"), ("mateo", "Mixteco. San Isidro del Cerro."),
                   ("xochitl", "Entonces sabes por qué peleamos. Ahora ayúdanos a dejar de pelear.")]),
    ],
    despues=dict(titulo="Diario de Mateo", texto=(
        "«Xóchitl tiene la edad de Lucía. Perdió a su esposo en el 2008, en un desalojo. Ella dice que el "
        "Alacrán le prometió a Ernesto que el monte sería suyo si le cuidaba la ruta de la cocaína. "
        "Hoy un soldado y una guerrillera caminaron juntos por la selva. Quién lo iba a decir.»")),
)

mision(
    titulo="Bajo la tormenta", lugar="Selva de los Chimalapas", fecha="18 de julio de 2019", mapa="selva",
    hora="tormenta", inicio="base_fob", mirar="cueva", aliados=dict(nombres=["ramirez"], n=5),
    grupos=[G("cerco", 12, "cueva", "rondador", "ejlnz",
              rehenes=dict(n=3, nombres=["chapulin", "Sdo. Pacheco", "Sdo. Lara"], estilo="soldado"))],
    briefing=("La patrulla del Chapulín quedó cercada en la cueva durante la tormenta; tres heridos sin radio. "
              "Los helicópteros no vuelan con este tiempo. Vas a pie, con Ramírez, a sacarlos."),
    fases=[
        F("ir", "Avanza hacia la cueva bajo la tormenta", en="cerro", dlg=[
            ("ramirez", "El Chapulín es un payaso, pero es nuestro payaso. Nadie se queda."),
        ]),
        F("eliminar", "Rompe el cerco de la cueva", tag="cerco", minimo=0.8),
        F("rescatar", "Libera a la patrulla atrapada (mantén E)",
          fin_dlg=[("chapulin", "¡Oaxaqueño! Sabía que vendrías. Le prometí a la Virgen dejar de hacer trampa en el dominó.")]),
        F("extraer", "Regresa a la base avanzada", en="base_fob", heli=False,
          spawn=[G("persecucion", 6, "vado", "cazador", "ejlnz")]),
    ],
    despues=dict(titulo="Fiebre", texto=(
        "Esa noche el Chapulín deliró de fiebre. Hablaba de su mamá en Coatzacoalcos y de un sombrero de charro. "
        "Mateo se quedó despierto a su lado y le contó de San Isidro: de la neblina que sube del barranco, "
        "del olor a leña, de Itzel dormida con la boina puesta. Al amanecer el Chapulín dijo: "
        "«Cuando acabe esto, me invitas a tu pueblo. Quiero ver si es cierto que ustedes comen chapulines.»")),
)

mision(
    titulo="El campamento de Ernesto", lugar="Selva de los Chimalapas", fecha="30 de agosto de 2019", mapa="selva",
    hora="noche", inicio="ruinas", mirar="campamento", aliados=dict(nombres=["ramirez", "chapulin"], n=7),
    grupos=[G("campo", 14, "campamento", "guardian", "ejlnz"), G("sicarios", 6, "campamento", "rondador", "cartel")],
    briefing=("Con los nombres de Xóchitl ubicamos el campamento principal de Ernesto, con un depósito de armas "
              "del Alacrán. Destruye el depósito. Ernesto no está: salió a la sierra a reunirse con sus socios."),
    fases=[
        F("eliminar", "Asalta el campamento", tags=["campo", "sicarios"], minimo=0.8, dlg=[
            ("ramirez", "Rápido y limpio. Los que se rindan, se respetan. Somos ejército, no gavilla."),
        ]),
        F("destruir", "Destruye el depósito de armas", claves=["campamento"],
          fin_dlg=[("chapulin", "Ya no van a tener con qué, ¿verdad?"),
                   ("ramirez", "Mientras haya dinero, siempre van a tener con qué. Por eso hay que ir por el dinero.")]),
    ],
    despues=dict(titulo="Carta de Tomás", texto=(
        "La primera carta de Tomás en un año. Letra apurada. «Carnal: no me escribas al pueblo. Estoy bien, "
        "trabajo en Michoacán con unos señores. No me mandes sermones. Ya me compré una troca. Mamá dice que "
        "andas en la selva. Cuídate de los guerrilleros. — T.» El sobre olía a cigarro. No tenía remitente.")),
)

mision(
    titulo="Contraofensiva", lugar="Base avanzada, Chimalapas", fecha="21 de septiembre de 2019", mapa="selva",
    hora="atardecer", inicio="base_fob", mirar="vado", aliados=dict(nombres=["ramirez", "chapulin"], n=9),
    briefing=("Ernesto y los sicarios del Alacrán lanzaron todo contra la base avanzada. Es la batalla más "
              "grande que ha visto el pelotón. Aguanta hasta que lleguen los refuerzos de la Zona Militar."),
    fases=[
        F("dialogo", "Prepara la defensa", dlg=[
            ("ramirez", "¡A sus posiciones! ¡Ametralladora al norte, tiradores al vado!"),
            ("chapulin", "Oaxaqueño, si me muero, mi sombrero es tuyo."),
            ("mateo", "No te vas a morir. Me debes tres sueldos de dominó."),
        ]),
        F("defender", "Resiste el asalto a la base", en="base_fob", tiempo=200,
          oleadas=dict(desde=["vado", "milpa", "cerro", "puente"], n=5, cada=18, fac="ejlnz"),
          spawn=[G("sicarios", 6, "puente", "cazador", "cartel")],
          fin_dlg=[("radio", "Centauro: refuerzos aterrizando. Bien hecho, Halcón Uno."),
                   ("ramirez", "Aguantamos. Mañana vamos por Ernesto.")]),
    ],
    despues=dict(titulo="Diario de Mateo", texto=(
        "«Hoy matamos a muchos. Los cuerpos estaban en la milpa. Había muchachos de quince años con paliacate "
        "rojo. Ramírez los cubrió con hojas de plátano. «Cada uno tenía una madre», dijo. "
        "Esta noche escribí la carta para Lucía tres veces y la rompí las tres.»")),
)

mision(
    titulo="La paz del monte", lugar="La cueva, Chimalapas", fecha="4 de octubre de 2019", mapa="selva", hora="amanecer",
    inicio="base_fob", mirar="cueva", aliados=dict(nombres=["ramirez", "chapulin"], n=7),
    grupos=[G("escolta", 10, "cueva", "guardian", "ejlnz",
              capo=dict(nombre="Comandante Ernesto", huida="cascada", vivo=True)),
            G("monte", 6, "cerro", "rondador", "ejlnz")],
    briefing=("Ernesto se esconde en la cueva. Xóchitl pidió que lo capturen vivo para que la comunidad lo juzgue "
              "en asamblea y para firmar la tregua. Captúralo antes de que huya por la cascada."),
    fases=[
        F("ir", "Avanza hacia la cueva", en="cerro", radio=14),
        F("capturar", "Captura vivo al Comandante Ernesto (dispárale a las piernas, espósalo con E)", dlg=[
            ("ramirez", "Vivo, Santiago. Si lo matamos, lo hacemos mártir. Si lo capturamos, lo hacemos juzgar."),
        ], fin_dlg=[("mateo", "¡Lo tengo! ¡Ernesto está esposado!"),
                    ("ramirez", "¡Bien hecho, muchacho! ¡Ahora sí, a casa!"),
                    ("chapulin", "¡Sargento! ¡Sargento, francotirador en la cascada!"),
                    ("ramirez", "Santiago... cuida a esta bola de pelones. Y a tu niña... también."),
                    ("mateo", "¡Sargento! ¡Médico! ¡MÉDICO!")]),
        F("eliminar", "Elimina al francotirador y a los últimos hombres de Ernesto", tags=["monte"], minimo=0.7,
          spawn=[G("ultimos", 5, "cascada", "cazador", "ejlnz")]),
    ],
    despues=dict(titulo="Tregua", texto=(
        "El Sargento Primero Abundio Ramírez murió a las 7:40 de la mañana, en la selva, con la placa de Vázquez "
        "todavía en la bolsa. Dos semanas después, en la asamblea de Santa Rosa, la facción de Xóchitl firmó la "
        "tregua con el gobierno. Don Severiano le regaló a Mateo un morral tejido. "
        "Ese mismo día le llegó el ascenso a cabo, y la orden: escuela de artilleros, Tamaulipas.")),
)

MISIONES = M

from . import campana_datos_b  # noqa: E402,F401  (actos III a V)
