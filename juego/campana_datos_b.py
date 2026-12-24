"""Campana, actos III a V (misiones 21 a 50). Se carga desde campana_datos."""
from .campana_datos import F, G, mision


def emb(en, grupo, bloqueo=False, dlg=None, texto=None):
    d = dict(en=en, grupo=grupo, bloqueo=bloqueo, dlg=dlg or [])
    if texto:
        d["texto"] = texto
    return d


# ======================================================================================== ACTO III
mision(
    titulo="La Frontera Chica", lugar="Carretera de la Frontera Chica, Tamaulipas", fecha="15 de febrero de 2020",
    mapa="carretera", hora="tarde", inicio="reten", mirar="destino",
    aliados=dict(nombres=["chapulin", "aguilar"], n=4),
    convoy=dict(ruta="ida", n=3, emboscadas=[
        emb(0.3, G("e1", 6, "gasolinera", "cazador", "cartel"), dlg=[("chapulin", "¡Nos tiran desde la gasolinera!")]),
        emb(0.55, G("e2", 9, "curva", "cazador", "cartel"), bloqueo=True,
            dlg=[("aguilar", "¡Bloqueo en la curva! ¡Camiones atravesados! ¡Santiago, barre la loma!")]),
        emb(0.8, G("e3", 6, "puente", "cazador", "cartel"), dlg=[("chapulin", "¡Más en el puente, oaxaqueño!")]),
    ]),
    briefing=("Cabo Mateo Santiago, artillero. La Frontera Chica de Tamaulipas es territorio del Cártel del Alacrán: "
              "pueblos vacíos, carreteras con narcobloqueos. Tu pelotón escolta un convoy de víveres al destacamento "
              "del este. Tú vas en la torreta del segundo Humvee; el Chapulín maneja. La Teniente Laura Aguilar manda."),
    fases=[
        F("convoy", "Protege el convoy desde la torreta hasta el destacamento", dlg=[
            ("aguilar", "Santiago, me dijeron que eres bueno. En esta carretera, bueno no alcanza: hay que ser rápido."),
            ("chapulin", "Yo manejo, tú disparas. Como en las maquinitas de mi pueblo."),
        ], fin_dlg=[("aguilar", "Llegamos. Cuatro llantas ponchadas y nadie muerto. Buen debut, artillero.")]),
    ],
    despues=dict(titulo="Diario de Mateo", texto=(
        "«En la torreta se ve todo: los pueblos sin gente, las casas con «SE VENDE» pintado a mano, las cruces "
        "en la cuneta. La teniente Aguilar es de Monterrey, no se ríe nunca. El Chapulín dice que está enamorado. "
        "Yo pienso en Ramírez. Le hubiera gustado ver al pelón en la torreta.»")),
)

mision(
    titulo="El retén", lugar="Retén militar, Frontera Chica", fecha="3 de marzo de 2020", mapa="carretera",
    hora="noche", inicio="reten", mirar="gasolinera", aliados=dict(nombres=["chapulin", "aguilar"], n=7),
    briefing=("El Alacrán quiere el retén fuera de la carretera: es el único punto donde revisamos sus camiones. "
              "Esta noche vienen con todo. Mantén el retén."),
    fases=[
        F("dialogo", "Prepárate", dlg=[
            ("aguilar", "Llamaron a la radio de la policía: «hoy les toca a los guachos del retén». Que vengan."),
        ]),
        F("defender", "Defiende el retén", en="reten", tiempo=170,
          oleadas=dict(desde=["gasolinera", "rancho", "loma"], n=5, cada=20, fac="cartel"),
          fin_dlg=[("aguilar", "Se acabó. Cuenten municiones. Y alguien hágale un café al Chapulín, que se durmió parado.")]),
    ],
    despues=dict(titulo="Llamada", texto=(
        "«Mateo, vino un señor a la casa preguntando por Tomás. Educado, de camioneta. Dijo que era su patrón y "
        "que le mandaba saludos a tu mamá.» Mateo apretó el teléfono. «¿Cómo era, Lucía?» «Güero. Con una cicatriz "
        "en la ceja.» Esa noche Mateo le preguntó a inteligencia. Le dieron un nombre: el Güero Salas, reclutador del Alacrán.")),
)

mision(
    titulo="Pueblo fantasma", lugar="Poblado de San Fermín, Tamaulipas", fecha="22 de abril de 2020",
    mapa="carretera", hora="atardecer", inicio="reten", mirar="poblado",
    aliados=dict(nombres=["chapulin", "aguilar"], n=4),
    convoy=dict(ruta="poblado", n=3, emboscadas=[
        emb(0.35, G("p1", 10, "plaza_poblado", "cazador", "cartel"), bloqueo=True,
            dlg=[("aguilar", "¡Emboscada en la plaza! ¡Están en las azoteas!")]),
        emb(0.7, G("p2", 6, "caseta", "cazador", "cartel"),
            dlg=[("chapulin", "¡Pick-ups en la caseta! ¡Con ametralladoras atrás!")]),
    ]),
    briefing=("San Fermín tenía dos mil habitantes. Hoy quedan cuarenta. El Alacrán usa el pueblo como base. "
              "El convoy cruza por la calle principal para llevar víveres a las familias que quedan."),
    fases=[
        F("convoy", "Escolta el convoy por el pueblo", dlg=[
            ("chapulin", "Mira, oaxaqueño: una escuela con las ventanas tapadas con tablas. Como en las películas de zombis."),
        ]),
        F("eliminar", "Limpia las calles del pueblo", tags=["p1", "p2"], minimo=0.9,
          fin_dlg=[("aguilar", "Que bajen los víveres. Y que alguien hable con la señora de la tienda: lleva tres días llorando.")]),
    ],
    despues=dict(titulo="La señora de la tienda", texto=(
        "Doña Carmen tenía un hijo de diecisiete años. Se lo llevaron hace un mes «a trabajar». Mateo le dejó su "
        "ración de chocolate y no supo qué más decir. En la noche le escribió a Tomás a una dirección de "
        "Michoacán que le consiguió Lucía: «Regresa. Te pago lo que debas. Regresa.» La carta volvió sin abrir.")),
)

mision(
    titulo="Narcobloqueos", lugar="Guadalajara, Jalisco", fecha="9 de junio de 2020", mapa="ciudad", hora="atardecer",
    inicio="base", mirar="plaza", aliados=dict(nombres=["chapulin", "aguilar"], n=4),
    convoy=dict(por=["base", "plaza", "gasolinera", "bodegas"], n=3, emboscadas=[
        emb(0.25, G("c1", 8, "plaza", "cazador", "cartel"), bloqueo=True,
            dlg=[("aguilar", "¡Camión quemado en la plaza! ¡Bloqueo!")]),
        emb(0.6, G("c2", 8, "gasolinera", "cazador", "cartel"), bloqueo=True,
            dlg=[("chapulin", "¡Están quemando la gasolinera! ¡Esto va a volar!")]),
        emb(0.85, G("c3", 6, "estacionamiento", "cazador", "cartel")),
    ]),
    briefing=("Capturaron a un operador del Alacrán y la ciudad amaneció con bloqueos y camiones incendiados. "
              "Escolta el convoy que lleva al detenido al cuartel, al otro lado de la ciudad."),
    fases=[
        F("convoy", "Escolta al detenido a través de la ciudad", dlg=[
            ("aguilar", "Toda la ciudad está paralizada. Los civiles se esconden. Cuidado con tus disparos, Santiago."),
        ], fin_dlg=[("aguilar", "Paquete entregado. La ciudad respira.")]),
    ],
    despues=dict(titulo="Noticias", texto=(
        "En la televisión del comedor salió el convoy: «jornada violenta en Guadalajara». Se veía la torreta "
        "y una silueta con casco. Doña Esperanza llamó llorando: «¡Te vi en la tele, mijo! ¡Te vi!» "
        "Itzel había recortado la foto del periódico y la pegó junto a su cama.")),
)

mision(
    titulo="El taller de blindaje", lugar="Culiacán, Sinaloa", fecha="17 de julio de 2020", mapa="colonia", hora="noche",
    inicio="base", mirar="taller", aliados=dict(nombres=["chapulin", "aguilar"], n=8),
    grupos=[G("taller", 12, "taller", "guardian", "cartel"), G("bodega", 8, "bodega", "guardian", "cartel"),
            G("colonia", 8, "casa", "rondador", "cartel")],
    briefing=("En una colonia de Culiacán, el Alacrán blinda camionetas para sus convoyes. Destruye el taller y la "
              "bodega de blindaje. Ojo: la colonia entera está vigilada por halcones."),
    fases=[
        F("eliminar", "Toma el taller", tag="taller", minimo=0.8, dlg=[
            ("halcon", "Ahí van los guachos por el taller. Avísenle al patrón."),
        ]),
        F("destruir", "Destruye el taller y la bodega", claves=["taller", "bodega"],
          spawn=[G("refuerzo", 8, "abarrotes", "cazador", "cartel")],
          fin_dlg=[("aguilar", "Una semana de producción menos. Le duele más eso que cien detenidos.")]),
    ],
    despues=dict(titulo="Diario de Mateo", texto=(
        "«Encontramos en el taller una foto de grupo: veinte muchachos con armas, sonriendo, en una fiesta. "
        "Busqué la cara de Tomás. No estaba. Me dio alivio y después me dio vergüenza el alivio, porque "
        "los otros diecinueve también eran hermanos de alguien.»")),
)

mision(
    titulo="Un nombre en el teléfono", lugar="Pista clandestina, Michoacán", fecha="30 de agosto de 2020",
    mapa="pista", hora="amanecer", inicio="base", mirar="hangares", aliados=dict(nombres=["chapulin", "aguilar"], n=8),
    grupos=[G("hangares", 12, "hangares", "guardian", "cartel"), G("pista", 8, "avioneta", "rondador", "cartel")],
    briefing=("Una pista clandestina en Michoacán donde aterrizan avionetas con cocaína. Toma los hangares y "
              "recupera los teléfonos de los operadores: inteligencia quiere saber quién recluta para el Alacrán."),
    fases=[
        F("eliminar", "Toma los hangares", tag="hangares", minimo=0.8),
        F("recoger", "Recupera los teléfonos de los operadores", claves=["hangares", "combustible"], objeto="teléfono",
          fin_dlg=[("mateo", "Teniente... en este teléfono hay una foto de mi hermano."),
                   ("aguilar", "¿Tu hermano? Santiago, mírame."),
                   ("mateo", "Tomás. Con un radio, en un retén de ellos. Y el contacto dice «Güero Salas»."),
                   ("aguilar", "Esto lo vamos a reportar. Juntos. No vas a hacer ninguna tontería.")]),
        F("eliminar", "Termina de asegurar la pista", tag="pista", minimo=0.8),
    ],
    despues=dict(titulo="La llamada que no contestó", texto=(
        "Mateo marcó once veces al número de Tomás. A la doce contestó un hombre: «¿El hermano guacho? Tomás "
        "está bien, cabo. Trabaja para nosotros ahora. Cuide a su familia, ¿eh? San Isidro está muy solito.» "
        "Colgaron. Mateo vomitó detrás del hangar. Aguilar lo encontró ahí y no dijo nada; le dio agua.")),
)

mision(
    titulo="Puerto Ventura", lugar="Puerto Ventura, costa de Michoacán", fecha="12 de octubre de 2020", mapa="puerto",
    hora="noche", inicio="entrada_puerto", mirar="contenedores", aliados=dict(nombres=["chapulin", "aguilar"], n=4),
    convoy=dict(ruta="puerto", n=3, emboscadas=[
        emb(0.4, G("cont", 10, "contenedores", "cazador", "cartel"), bloqueo=True,
            dlg=[("aguilar", "¡Nos esperaban entre los contenedores!")]),
    ]),
    grupos=[G("muelle", 10, "muelle", "guardian", "cartel")],
    briefing=("Por Puerto Ventura entran los precursores químicos del Alacrán. Escolta al equipo de la fiscalía "
              "hasta el muelle y asegura el contenedor marcado. La aduana está comprada: no confíes en nadie."),
    fases=[
        F("convoy", "Escolta al equipo hasta el muelle"),
        F("eliminar", "Asegura el muelle", tag="muelle", minimo=0.8),
        F("recoger", "Recupera el manifiesto de carga en la aduana", claves=["aduana"], objeto="manifiesto",
          spawn=[G("aduana", 6, "aduana", "guardian", "cartel")],
          fin_dlg=[("aguilar", "Aquí está todo: barcos, fechas y un nombre. «La Patrona»."),
                   ("chapulin", "¿La Patrona? Suena a telenovela."),
                   ("aguilar", "Las telenovelas no tienen cuarenta toneladas de químicos.")]),
    ],
    despues=dict(titulo="Carta de Lucía", texto=(
        "«Mateo: pasaron dos camionetas por el pueblo, despacito, frente a la casa. Tu mamá ya no sale a la "
        "misa de seis. El presidente municipal dice que no podemos hacer nada. Itzel pregunta por qué ya no "
        "vamos a la milpa. Le dije que es temporada de lluvias. No me gusta mentirle.»")),
)

mision(
    titulo="Fuego en la caseta", lugar="Carretera de la Frontera Chica", fecha="28 de noviembre de 2020",
    mapa="carretera", hora="atardecer", inicio="destino", mirar="reten", aliados=dict(nombres=["chapulin", "aguilar"], n=4),
    convoy=dict(ruta="vuelta", n=3, emboscadas=[
        emb(0.25, G("v1", 8, "puente", "cazador", "elite"), bloqueo=True,
            dlg=[("aguilar", "¡Puente bloqueado! ¡Traen equipo táctico, no son halcones!")]),
        emb(0.55, G("v2", 10, "caseta", "cazador", "cartel"), bloqueo=True,
            dlg=[("chapulin", "¡La caseta! ¡Lanzacohetes en el techo!")]),
        emb(0.8, G("v3", 8, "loma", "cazador", "cartel")),
    ]),
    briefing=("Regreso al retén con el detenido más importante del año. El Alacrán sabe la ruta: hay un infiltrado. "
              "Va a ser la emboscada más grande que has visto. Sobrevive y llega al retén."),
    fases=[
        F("convoy", "Sobrevive a la emboscada y llega al retén", dlg=[
            ("aguilar", "Alguien vendió la ruta. Santiago, Chapulín: si esto se pone feo, no se separen."),
        ], fin_dlg=[("aguilar", "...Llegamos. Llegamos.")]),
    ],
    despues=dict(titulo="Diario de Mateo", texto=(
        "«Perdimos dos vehículos y a tres compañeros. El Chapulín manejó con una llanta reventada siete "
        "kilómetros. Yo no sentía los brazos de tanto disparar. En la noche, Aguilar me dijo que el infiltrado "
        "era un agente de tránsito de Reynosa. Cobraba cinco mil pesos por avisar. Cinco mil pesos. "
        "Tres compañeros.»")),
)

mision(
    titulo="La casa del Cuervo", lugar="Culiacán, Sinaloa", fecha="15 de enero de 2021", mapa="colonia", hora="noche",
    inicio="base", mirar="casa", aliados=dict(nombres=["chapulin", "aguilar"], n=8),
    grupos=[G("casa", 12, "casa", "guardian", "elite", capo=dict(nombre="El Cuervo", huida="bodega", vivo=True)),
            G("colonia", 10, "cancha", "rondador", "cartel"), G("escuela", 6, "escuela", "rondador", "cartel")],
    briefing=("El Cuervo es el jefe de plaza del Alacrán en Culiacán y el que ordenó la emboscada de la caseta. "
              "Está en una casa de seguridad. Captúralo vivo: puede llevarnos al Tecolote, el líder del cártel. "
              "Si huye a la bodega, lo perdemos."),
    fases=[
        F("ir", "Acércate a la casa de seguridad", en="casa", radio=25),
        F("capturar", "Captura vivo a El Cuervo (dispara a las piernas y espósalo con E)", dlg=[
            ("aguilar", "Vivo, Santiago. Por los tres de la caseta. Vivo."),
        ], fin_dlg=[("cuervo", "¿Tú eres el hermano de Tomasito? Ja. El Tecolote te va a mandar saludar a tu pueblo."),
                    ("mateo", "Repite eso."),
                    ("aguilar", "¡Santiago! Suéltalo. Ya está esposado. Ya ganaste.")]),
        F("extraer", "Saca al detenido por la escuela", en="escuela",
          spawn=[G("rescate", 8, "abarrotes", "cazador", "elite")]),
    ],
    despues=dict(titulo="Interrogatorio", texto=(
        "El Cuervo habló doce horas después. Dio rutas, casas, cuentas. Y un apodo que Mateo no olvidaría: "
        "El Tecolote, Aurelio Barrera, el hombre que nunca sale de día. También dijo que a Tomás lo tenían "
        "en Michoacán cuidando una pista, y que el Güero Salas «se lo había ganado jugando cartas».")),
)

mision(
    titulo="Plaza caliente", lugar="Guadalajara, Jalisco", fecha="2 de febrero de 2021", mapa="ciudad", hora="noche",
    inicio="mercado", mirar="plaza", aliados=dict(nombres=["chapulin", "aguilar"], n=9),
    civiles=[dict(nombre="Civil", en="mercado", n=6, estilo="hombre", exacto=False, tag="civiles"),
             dict(nombre="Civil", en="plaza", n=4, estilo="mujer", exacto=False, tag="civiles")],
    briefing=("La captura del Cuervo provocó la respuesta del Alacrán: atacaron un mercado lleno de gente en "
              "Guadalajara. Tu pelotón es el primero en llegar. Protege a los civiles hasta que lleguen las ambulancias."),
    fases=[
        F("defender", "Protege a los civiles en el mercado", en="mercado", tiempo=180,
          oleadas=dict(desde=["plaza", "gasolinera", "estacionamiento"], n=5, cada=18, fac="elite"), proteger="civiles",
          fallo="Los civiles del mercado murieron.",
          dlg=[("aguilar", "¡Civiles al fondo del mercado! ¡Formen una línea!")],
          fin_dlg=[("aguilar", "Llegaron las ambulancias. Santiago... ven acá."),
                   ("aguilar", "Te propuse para el curso de fuerzas especiales. Los Murciélagos. Ya te llegó el ascenso a sargento."),
                   ("mateo", "Teniente, yo... mi familia está sola."),
                   ("aguilar", "Por eso mismo. Ahí es donde se va por los que mandan. Por el Tecolote.")]),
    ],
    despues=dict(titulo="Sargento", texto=(
        "Tres años de servicio. Mateo cosió los galones de sargento en una banca del cuartel. El Chapulín, "
        "ascendido a cabo, le regaló una botella de mezcal oaxaqueño «de contrabando». Lucía no contestó esa "
        "noche. Ni la siguiente. Al tercer día llegó un mensaje: «Itzel está en el hospital de Oaxaca. "
        "No es el asma. Es el corazón.»")),
)

# ======================================================================================== ACTO IV
mision(
    titulo="Tierra Caliente", lugar="Rancho de Tierra Caliente, Michoacán", fecha="10 de abril de 2021", mapa="pista",
    hora="tarde", inicio="base", mirar="rancho", aliados=dict(nombres=["chapulin", "aguilar"], n=8),
    grupos=[G("rancho", 14, "rancho", "guardian", "cartel"), G("plantio", 8, "plantio", "rondador", "cartel"),
            G("cerro", 6, "cerro", "rondador", "elite")],
    briefing=("Itzel necesita una cirugía de corazón. El seguro militar la cubre, pero hay lista de espera. Mateo "
              "pidió permiso; se lo negaron: operación prioritaria. Según el Cuervo, en este rancho entrenan a los "
              "reclutas del Güero Salas. Tal vez Tomás esté aquí."),
    fases=[
        F("eliminar", "Toma el rancho", tag="rancho", minimo=0.8, dlg=[
            ("chapulin", "Oaxaqueño, ¿y tu niña?"),
            ("mateo", "En lista de espera. Lucía no duerme. Yo tampoco."),
            ("chapulin", "Ahorita acabamos esto y te consigo permiso aunque tenga que robarme un helicóptero."),
        ]),
        F("recoger", "Busca la lista de reclutas", claves=["rancho", "cerro"], objeto="lista de reclutas",
          spawn=[G("cerro2", 6, "cerro", "cazador", "elite")],
          fin_dlg=[("mateo", "Tomás Santiago López. Trasladado a Puerto Ventura. «Castigo». Fecha: hace dos semanas."),
                   ("aguilar", "Castigo... Lo van a usar de mula o de carne de cañón. Hay que movernos rápido.")]),
    ],
    despues=dict(titulo="Hospital Civil de Oaxaca", texto=(
        "Lucía mandó un audio. Se oían máquinas. «Ya le pusieron fecha, Mateo. Dice el doctor que es una "
        "operación delicada pero que es fuerte, como tú. Itzel quiere que le mandes una foto con tu casco nuevo.» "
        "Mateo se tomó la foto esa noche, con la cara pintada de negro. La borró y se tomó otra sonriendo.")),
)

mision(
    titulo="Regreso a Los Amates", lugar="Los Amates, Guerrero", fecha="2 de mayo de 2021", mapa="barranca",
    hora="noche", inicio="puesto", mirar="los_amates", aliados=dict(nombres=["chapulin", "aguilar"], n=8),
    civiles=[dict(clave="maestra", en="los_amates", estilo="mujer"),
             dict(nombre="Vecino", en="los_amates", n=5, estilo="hombre", exacto=False, tag="pueblo"),
             dict(nombre="Vecina", en="iglesia", n=4, estilo="mujer", exacto=False, tag="pueblo")],
    briefing=("El Profe, socio del Alacrán en Guerrero, atacó de nuevo Los Amates: quiere el pueblo para sembrar. "
              "Hace tres años aquí disparaste por primera vez. La Maestra Ofelia sigue dando clases. "
              "Defiende el pueblo."),
    fases=[
        F("ir", "Llega a Los Amates", en="los_amates", radio=15),
        F("hablar", "Habla con la Maestra Ofelia", con="maestra", charla=[
            ("maestra", "¡El muchacho de la Mixteca! Ya es sargento. Se le ve cansado, mijo."),
            ("mateo", "Maestra, métase a la iglesia con los niños. Ahorita vienen."),
            ("maestra", "Treinta y un años dando clases aquí. No me voy a esconder de un tal Profe que no sabe ni sumar."),
        ]),
        F("defender", "Defiende Los Amates", en="iglesia", tiempo=170,
          oleadas=dict(desde=["amapola", "aserradero", "camino", "vado"], n=5, cada=17, fac="gavilla"),
          proteger="pueblo", fallo="El Profe arrasó Los Amates.",
          fin_dlg=[("maestra", "Los niños hicieron un dibujo de ustedes. Ándele, lléveselo para su hija."),
                   ("mateo", "(Un soldado con un corazón enorme. Igualito al de Itzel.)")]),
    ],
    despues=dict(titulo="Diario de Mateo", texto=(
        "«Los niños de Los Amates ya no se esconden cuando pasamos. Algo hicimos bien en tres años. "
        "Ramírez estaría contento. Mañana vamos por El Profe. Dicen que antes de narco fue maestro de verdad, "
        "que lo corrieron por borracho. La maestra Ofelia dice que eso es lo que más le duele.»")),
)

mision(
    titulo="El Profe", lugar="Aserradero, Guerrero", fecha="3 de mayo de 2021", mapa="barranca", hora="amanecer",
    inicio="los_amates", mirar="aserradero", aliados=dict(nombres=["chapulin", "aguilar"], n=7),
    grupos=[G("aserradero", 12, "aserradero", "guardian", "gavilla",
              capo=dict(nombre="El Profe", huida="cueva", vivo=True, sombrero=(200, 180, 120))),
            G("monte", 8, "mirador", "rondador", "gavilla")],
    briefing=("El Profe duerme en el aserradero reconstruido. Captúralo vivo antes de que escape a la cueva. Con su "
              "testimonio, el Alacrán pierde Guerrero."),
    fases=[
        F("capturar", "Captura vivo a El Profe", dlg=[
            ("aguilar", "Que no llegue a la cueva. Ahí tiene túneles hasta el otro lado del cerro."),
        ], fin_dlg=[("profe", "Yo enseñaba historia, sargento. ¿Sabe cuántas guerras ha tenido este país?"),
                    ("mateo", "Las suficientes para que usted ya debiera haber aprendido.")]),
        F("eliminar", "Elimina a los hombres del Profe que quedan", tags=["monte"], minimo=0.7),
    ],
    despues=dict(titulo="Una dirección", texto=(
        "El Profe dio el dato a cambio de que no lo trasladaran a un penal del norte: en Puerto Ventura, en la "
        "bodega sur, el Güero Salas tiene encerrados a una docena de reclutas «castigados». "
        "«Su hermanito ahí está, sargento. Si llega a tiempo.»")),
)

mision(
    titulo="Hermano", lugar="Puerto Ventura, Michoacán", fecha="6 de mayo de 2021", mapa="puerto", hora="noche",
    inicio="faro", mirar="bodega_sur", aliados=dict(nombres=["chapulin", "aguilar"], n=7),
    grupos=[G("bodega", 12, "bodega_sur", "guardian", "elite",
              rehenes=dict(n=3, nombres=["tomas", "Recluta Beto", "Recluta Saúl"], estilo="hombre")),
            G("patio", 10, "contenedores", "rondador", "cartel"), G("muelle", 6, "muelle", "rondador", "cartel")],
    briefing=("Tomás está en la bodega sur del puerto con otros reclutas forzados. Entra por el faro, libéralos y "
              "sácalos por la playa, donde espera una lancha de la Marina. Mantén la cabeza fría, sargento."),
    fases=[
        F("ir", "Infíltrate desde el faro hasta los contenedores", en="contenedores", radio=20),
        F("eliminar", "Neutraliza a los guardias de la bodega sur", tag="bodega", minimo=0.8, dlg=[
            ("aguilar", "Santiago, te conozco: no entres corriendo. Esquina, centro, esquina."),
        ]),
        F("rescatar", "Libera a los reclutas — y a Tomás (mantén E)", fin_dlg=[
            ("tomas", "¿Mateo? ...¿Mateo? Perdóname, carnal. Perdóname. Yo nomás quería que mamá no..."),
            ("mateo", "Cállate y camina detrás de mí. Ya te regaño en la casa."),
        ]),
        F("extraer", "Llévalos a la playa", en="playa", heli=False,
          spawn=[G("salas", 10, "bodega_norte", "cazador", "elite")],
          fin_dlg=[("chapulin", "¡Lancha en la playa! ¡Suban, suban!")]),
    ],
    despues=dict(titulo="La lancha", texto=(
        "Tomás lloró todo el camino. Tenía marcas de cuerda en las muñecas y una quemadura de cigarro en el "
        "cuello. Contó que el Güero Salas lo puso a cuidar una pista; que cuando quiso irse, lo golpearon. "
        "Que el Tecolote vino una vez a la pista, de noche, y que nunca se quita los lentes oscuros. "
        "La fiscalía lo declaró testigo protegido. Mañana lo trasladan en convoy.")),
)

mision(
    titulo="Último viaje del Chapulín", lugar="Carretera de la Frontera Chica", fecha="9 de mayo de 2021",
    mapa="carretera", hora="noche", inicio="reten", mirar="destino",
    aliados=dict(nombres=["chapulin", "aguilar"], n=4),
    convoy=dict(ruta="ida", n=3, emboscadas=[
        emb(0.2, G("n1", 8, "gasolinera", "cazador", "elite"), dlg=[("aguilar", "¡Nos estaban esperando!")]),
        emb(0.5, G("n2", 12, "curva", "cazador", "elite"), bloqueo=True,
            dlg=[("chapulin", "¡Curva bloqueada! ¡Agárrate, oaxaqueño, que nos vamos a la cuneta!")]),
        emb(0.78, G("n3", 10, "puente", "cazador", "elite"), bloqueo=True,
            dlg=[("aguilar", "¡Puente! ¡Lanzacohetes! ¡El vehículo dos está...!")]),
    ]),
    civiles=[dict(clave="tomas", en="reten", estilo="hombre", convoy=True)], proteger_familia=True,
    briefing=("Trasladar a Tomás, ahora testigo protegido, al destacamento donde lo recoge la fiscalía. "
              "El Alacrán ofreció un millón de pesos por su cabeza. Tú vas en la torreta del vehículo de Tomás. "
              "El Chapulín maneja."),
    fases=[
        F("convoy", "Protege a Tomás hasta el destacamento", dlg=[
            ("chapulin", "Oye, Tomás, ¿es cierto que en tu pueblo comen chapulines?"),
            ("tomas", "Con limón y chile. Bien buenos."),
            ("chapulin", "Ah, caray. Entonces no voy. Me da miedo que me confundan."),
        ], fin_dlg=[("aguilar", "¡Llegamos! ¡Médico al vehículo dos! ¡MÉDICO!"),
                    ("chapulin", "Oaxaqueño... ¿llegó tu hermano?"),
                    ("mateo", "Llegó, Efraín. Llegó gracias a ti."),
                    ("chapulin", "Te dejo... el sombrero. Para que te cases otra vez con Lucía... en tu pueblo... con chapulines."),
                    ("mateo", "No, no, no. Aguanta. ¡Aguanta, Chapulín!")]),
    ],
    despues=dict(titulo="Coatzacoalcos", texto=(
        "El cabo Efraín Jiménez fue enterrado en Coatzacoalcos, Veracruz, con un sombrero de charro sobre el "
        "ataúd. Su mamá le preguntó a Mateo si su hijo había sufrido. Mateo le mintió. Esa noche, en el hotel, "
        "pidió su permiso por primera vez en tres años, y por primera vez se lo dieron sin preguntar. "
        "Itzel entraba a cirugía en cuatro días.")),
)

mision(
    titulo="Casa", lugar="San Isidro del Cerro, Oaxaca", fecha="14 de mayo de 2021", mapa="oaxaca", hora="tarde",
    inicio="entrada", mirar="casa_familia", aliados=dict(n=0), armas=["pistola"], proteger_familia=True,
    civiles=[dict(clave="mama", en="casa_familia", estilo="anciana"),
             dict(clave="lucia", en="casa_familia", estilo="mujer"),
             dict(clave="itzel", en="casa_familia", estilo="nino", escala=0.62),
             dict(nombre="Vecino", en="plaza", n=4, estilo="hombre", exacto=False),
             dict(nombre="Vecina", en="mercado", n=3, estilo="mujer", exacto=False)],
    briefing=("La operación de Itzel salió bien. Tres días después la dieron de alta y Mateo la llevó a San Isidro "
              "a recuperarse. Llegas sin uniforme, con una pistola de cargo y el sombrero del Chapulín en la mano. "
              "Ve a tu casa. Tu familia te espera."),
    fases=[
        F("hablar", "Ve a tu casa y abraza a Itzel", con="itzel", charla=[
            ("itzel", "¡Papá! ¡Mira mi cicatriz! ¡Parece un cierre!"),
            ("mateo", "Es la cicatriz más valiente de toda la Mixteca."),
            ("itzel", "¿Y ese sombrero tan grande?"),
            ("mateo", "Era de un amigo. Se llamaba Efraín. Le decían Chapulín. Te hubiera hecho reír mucho."),
        ]),
        F("hablar", "Habla con tu mamá", con="mama", charla=[
            ("mama", "Tomás me habló. Dice que está en un lugar seguro, que no puede decir dónde. Que tú lo salvaste."),
            ("mama", "Mijo... tienes los ojos de tu papá cuando regresaba del norte. Cansados. ¿Qué te pasó allá?"),
            ("mateo", "Perdí a dos amigos, mamá. Y maté a muchos hermanos de alguien."),
            ("mama", "Entonces reza por ellos también. San Isidro no escoge a quién escucha."),
        ]),
        F("hablar", "Siéntate con Lucía", con="lucia", charla=[
            ("lucia", "Ya no eres el mismo, Mateo. Te prometí que no te iba a pedir nada, pero mírate."),
            ("mateo", "Me ofrecieron entrar a fuerzas especiales. Ganaría más. Y es para ir contra los que mandan."),
            ("lucia", "¿Contra los que se llevaron a Tomás?"), ("mateo", "Contra ellos."),
            ("lucia", "...Unas camionetas han pasado tres veces hoy. Despacio. Mateo, ¿nos vienen siguiendo?"),
        ]),
        F("defender", "¡Halcones del Alacrán en el pueblo! Defiende a tu familia", en="casa_familia", tiempo=120,
          oleadas=dict(desde=["entrada", "barranca_sur", "milpa"], n=3, cada=22, fac="cartel"),
          dlg=[("halcon", "Ahí está la casa del guacho. El patrón quiere al testigo... o a su familia."),
               ("mateo", "¡Lucía! ¡Agarra a Itzel y a mi mamá, al cuarto de atrás! ¡Pecho a tierra!")],
          fin_dlg=[("radio", "Sargento Santiago, aquí el destacamento de Tlaxiaco. Vamos llegando. Tres minutos."),
                   ("lucia", "Mateo... estás sangrando."),
                   ("mateo", "No es mía. ¿Itzel está bien?"),
                   ("itzel", "Tuve mucho miedo, papá. Como tú me dijiste. Para que regreses.")]),
    ],
    despues=dict(titulo="La decisión", texto=(
        "Esa noche la familia durmió en el cuartel de Tlaxiaco. La fiscalía les asignó protección y una casa en "
        "Oaxaca capital. Doña Esperanza no quería dejar el telar; Lucía lo desarmó y se lo llevó en el camión. "
        "Mateo firmó al día siguiente la solicitud para el curso de selección de los Murciélagos. "
        "En el espacio de «motivo» escribió una sola palabra: «Casa».")),
)

mision(
    titulo="La Patrona", lugar="Puerto Ventura, Michoacán", fecha="20 de junio de 2021", mapa="puerto",
    hora="amanecer", inicio="entrada_puerto", mirar="aduana", aliados=dict(nombres=["aguilar"], n=8),
    grupos=[G("aduana", 12, "aduana", "guardian", "elite",
              capo=dict(nombre="La Patrona", huida="barco", vivo=True)),
            G("grua", 8, "grua", "rondador", "cartel"), G("tanques", 6, "tanques", "guardian", "cartel")],
    briefing=("La Patrona controla el puerto para el Alacrán: barcos, aduanas y políticos. Hoy viene a la aduana a "
              "recibir un cargamento. Captúrala viva antes de que suba al barco. Es la última misión de Mateo con "
              "la Teniente Aguilar."),
    fases=[
        F("eliminar", "Abre paso hacia la aduana", tags=["grua"], minimo=0.7),
        F("capturar", "Captura viva a La Patrona", dlg=[
            ("aguilar", "Que no llegue al barco. Si zarpa, en doce horas está en Sudamérica."),
        ], fin_dlg=[("patrona", "Sargento, tengo más dinero del que usted verá en diez vidas. Ponga precio."),
                    ("mateo", "Ya tengo precio, señora. Se llama Efraín Jiménez. Usted no lo puede pagar.")]),
        F("eliminar", "Asegura el puerto", tags=["tanques", "aduana"], minimo=0.8),
    ],
    despues=dict(titulo="Despedida", texto=(
        "La Teniente Laura Aguilar le estrechó la mano en la pista del aeropuerto militar. «Ramírez te hizo "
        "soldado, Santiago. El Chapulín te hizo hermano. Yo nada más te enseñé a no hacer tonterías.» "
        "Fue la primera vez que Mateo la vio sonreír. «Vaya a matar al Tecolote. Digo, a capturarlo. Vivo.»")),
)

mision(
    titulo="Muro y túnel", lugar="Pueblo fronterizo, Sonora", fecha="18 de agosto de 2021", mapa="pueblo", hora="tarde",
    inicio="garita", mirar="plaza", aliados=dict(n=9),
    grupos=[G("plaza", 10, "plaza", "guardian", "cartel"), G("cantina", 8, "cantina", "guardian", "elite"),
            G("yonke", 10, "yonke", "guardian", "cartel"), G("panteon", 6, "panteon", "rondador", "cartel")],
    briefing=("Antes del curso de selección, una última operación como sargento de infantería: en un pueblo de "
              "Sonora, el Alacrán cruza droga a Estados Unidos por un túnel que sale del yonke. Toma el pueblo y "
              "destruye la entrada del túnel y la bodega de la cantina."),
    fases=[
        F("eliminar", "Toma la plaza", tag="plaza", minimo=0.8),
        F("destruir", "Destruye la bodega de la cantina y el túnel del yonke", claves=["cantina", "yonke"],
          spawn=[G("refuerzo", 8, "arroyo", "cazador", "cartel")],
          fin_dlg=[("mateo", "(Mi papá cruzó por aquí cerca. Por el desierto. Nunca llegó.)")]),
    ],
    despues=dict(titulo="Diario de Mateo", texto=(
        "«En el panteón de este pueblo hay una sección de cruces sin nombre. «Migrantes no identificados». "
        "Le pregunté al panteonero si había un registro. Me enseñó un cuaderno. Año 2004. «Masculino, 35 a 40 "
        "años, medalla de San Isidro Labrador.» Me quité la mía y la dejé en la cruce número catorce. "
        "Ya sé dónde está mi papá.»")),
)

mision(
    titulo="Selección", lugar="Centro de Adiestramiento Militar, Puebla", fecha="12 de octubre de 2021",
    mapa="cuartel", hora="noche", inicio="pista_inicio", mirar="pista_fin", aliados={},
    armas=["carabina", "tirador", "pistola"], frag=2,
    civiles=[dict(clave="sombra", en="pista_inicio", estilo="militar")],
    briefing=("El curso de selección de los Murciélagos: de 120 aspirantes quedarán 9. El Capitán Gerardo "
              "Villaseñor, «Sombra», evalúa en persona. Pista de obstáculos de noche, tiro de precisión y "
              "combate cuerpo a cuerpo en la aldea. Sin dormir."),
    fases=[
        F("pista", "Pista de obstáculos nocturna", limite=150, fallo_tiempo="Eliminado del curso por tiempo.", dlg=[
            ("sombra", "Santiago. Su expediente dice «terco». Aquí los tercos duran. Los valientes se mueren. Corra."),
        ]),
        F("ir", "Ve a la línea de tiro", en="linea_tiro"),
        F("tiro", "Tiro de precisión con el rifle de tirador (tecla 2)", n=10, limite=150,
          fallo_tiempo="Eliminado del curso: precisión insuficiente."),
        F("ir", "Ve a la aldea de práctica", en="aldea_practica"),
        F("tiro", "Combate en la aldea: limpia las casas", lista="dianas_aldea", limite=180,
          fallo_tiempo="Eliminado del curso.", fin_dlg=[
              ("sombra", "Treinta y siete horas sin dormir y todavía dispara a la cabeza. Bienvenido a la última semana, Santiago."),
          ]),
    ],
    despues=dict(titulo="Carta de Itzel", texto=(
        "Escrita con colores, una letra por color: «PAPÁ: YA CORRO SIN QUE ME DUELA. MI ABUELITA YA TEJIÓ UN "
        "MURCIÉLAGO EN EL TELAR PORQUE DICE QUE AHORA VAS A SER MURCIÉLAGO. ¿LOS MURCIÉLAGOS DUERMEN DE CABEZA? "
        "TE QUIERO MÁS QUE AL CHOCOLATE. ITZEL.»")),
)

mision(
    titulo="Semana del infierno", lugar="Sierra de Sinaloa", fecha="27 de octubre de 2021", mapa="sierra", hora="niebla",
    inicio="base", mirar="torre", aliados=dict(nombres=["sombra"], n=5, estilo="murcielago"),
    armas=["carabina", "pistola"],
    grupos=[G("torre", 8, "torre", "guardian", "elite"), G("plantio", 10, "plantio", "rondador", "cartel"),
            G("cabanas", 10, "cabanas", "guardian", "elite")],
    briefing=("Último ejercicio de supervivencia: cruzar la sierra hasta el rancho de extracción. Pero la sierra no "
              "es un ejercicio: una célula del Alacrán interceptó la radio del curso. Ahora es real. Llega al rancho."),
    fases=[
        F("eliminar", "Toma la torre de vigilancia", tag="torre", minimo=0.8, dlg=[
            ("sombra", "Aspirantes, cambio de planes: la munición de fogueo se queda. Se reparte real. Esto ya no es ejercicio."),
        ]),
        F("ir", "Cruza la sierra hacia las cabañas", en="cabanas", radio=20,
          spawn=[G("caza", 6, "vado", "cazador", "elite")]),
        F("eliminar", "Limpia las cabañas", tag="cabanas", minimo=0.8),
        F("extraer", "Llega al rancho de extracción", en="rancho",
          fin_dlg=[("sombra", "De ciento veinte, nueve. Santiago, usted es uno. Desde hoy es Murciélago."),
                   ("mateo", "A la orden, mi capitán."),
                   ("sombra", "Aquí no hay órdenes que repetir, hay misiones que nadie más puede hacer.")]),
    ],
    despues=dict(titulo="La boina negra", texto=(
        "Nueve boinas negras sobre nueve cabezas rapadas. En la ceremonia, el Capitán Villaseñor nombró a sus "
        "nuevos operadores. Entre ellos, la Sargento Rocío Méndez, tiradora y paramédica, de Zacatecas. "
        "«Nosotros no existimos», dijo Sombra. «Si morimos, morimos de un accidente de tránsito. "
        "Si ganamos, el mérito es de otro. ¿Alguien se quiere ir?» Nadie se fue.")),
)

# ======================================================================================== ACTO V
mision(
    titulo="Salto nocturno", lugar="Centro de Adiestramiento, Puebla", fecha="15 de enero de 2022", mapa="cuartel",
    hora="noche", inicio=dict(tipo="paracaidas", en="helipuerto", altura=380), mirar="aldea_practica",
    aliados=dict(nombres=["sombra", "rocio"], n=3),
    briefing=("Calificación de paracaidismo de caída libre nocturno (HALO). Salta del avión a 380 metros sobre el "
              "terreno, abre el paracaídas a tiempo (Espacio) y aterriza en el helipuerto. Después, combate "
              "simulado en la aldea con tu nuevo equipo."),
    fases=[
        F("paracaidas", "Aterriza en el helipuerto · WASD dirige · [Espacio] abre el paracaídas", en="helipuerto", dlg=[
            ("sombra", "Luz verde. ¡Salten, salten, salten!"),
            ("rocio", "¡Nos vemos abajo, oaxaqueño! ¡No te me vayas a estampar!"),
        ]),
        F("ir", "Reúnete con el equipo en la aldea", en="aldea_practica"),
        F("tiro", "Combate simulado en la aldea", lista="dianas_aldea", limite=150,
          fin_dlg=[("sombra", "Aprobado. Mañana el salto es real.")]),
    ],
    despues=dict(titulo="Diario de Mateo", texto=(
        "«Caer de noche es como estar en el pozo de agua del pueblo cuando era niño: todo negro, el corazón en "
        "la garganta. Rocío dice que ella reza el Ave María completo antes de abrir. Yo pienso en Itzel. "
        "Abro cuando termino de pensar en ella. Sombra dice que estamos listos. Yo no sé si alguien lo está.»")),
)

mision(
    titulo="Primera sangre", lugar="Rancho El Mirador, Sinaloa", fecha="2 de febrero de 2022", mapa="rancho",
    hora="noche", inicio=dict(tipo="paracaidas", en="lz", altura=420), mirar="mansion",
    aliados=dict(nombres=["sombra", "rocio"], n=4),
    grupos=[G("sendero", 6, "sendero", "rondador", "elite"), G("capilla", 6, "capilla", "guardian", "elite"),
            G("mirador", 6, "mirador", "guardian", "elite"), G("torres", 6, "torre_n", "guardian", "cartel")],
    briefing=("El Mirador: el rancho fortificado del Tecolote en la sierra de Sinaloa. Todavía no es el momento de "
              "asaltarlo. Salta de noche, infíltrate y recupera la información de la capilla y del mirador: "
              "planos, guardias, horarios. Si te detectan, sal de ahí."),
    fases=[
        F("paracaidas", "Salta y aterriza en la zona de aterrizaje", en="lz"),
        F("ir", "Avanza por el sendero", en="sendero", dlg=[
            ("sombra", "Silencio. En este rancho hay más cámaras que en un banco."),
        ]),
        F("recoger", "Recupera la información en la capilla y el mirador", claves=["capilla", "mirador"],
          objeto="disco duro", fin_dlg=[("rocio", "Lo tengo todo. Planos, turnos... y un túnel bajo la mansión.")]),
        F("extraer", "Regresa a la zona de aterrizaje para la extracción", en="lz",
          spawn=[G("alarma", 8, "porton", "cazador", "elite")],
          dlg=[("sombra", "Nos vieron. ¡A la zona de extracción, ya!")]),
    ],
    despues=dict(titulo="El túnel", texto=(
        "Los planos confirmaron lo que dijo Tomás: el Tecolote tiene un túnel de escape desde su despacho hasta "
        "fuera del muro. «Cuando vayamos por él, saldrá por ahí», dijo Sombra. «Y vamos a estar esperándolo.» "
        "Pero antes había que cortarle el dinero.")),
)

mision(
    titulo="El laboratorio del cañón", lugar="Rancho El Mirador, Sinaloa", fecha="20 de marzo de 2022", mapa="rancho",
    hora="amanecer", inicio="lz", mirar="laboratorio", aliados=dict(nombres=["sombra", "rocio"], n=5),
    grupos=[G("lab", 14, "laboratorio", "guardian", "elite"), G("sendero", 8, "sendero", "rondador", "cartel")],
    briefing=("En un cañón junto al rancho, el Tecolote produce fentanilo. Es la fuente del dinero que pagó la "
              "emboscada del Chapulín. Destruye el laboratorio."),
    fases=[
        F("eliminar", "Asalta el laboratorio", tag="lab", minimo=0.8),
        F("destruir", "Coloca cargas en el laboratorio", claves=["laboratorio"],
          fin_dlg=[("rocio", "Cuatro toneladas. Eso eran miles de muertos allá en el norte."),
                   ("mateo", "Y miles de pesos para comprar halcones de trece años aquí.")]),
        F("extraer", "Extracción en la zona de aterrizaje", en="lz",
          spawn=[G("respuesta", 10, "porton", "cazador", "elite")]),
    ],
    despues=dict(titulo="Llamada", texto=(
        "Lucía en altavoz, con Itzel y Doña Esperanza. Desde la casa de Oaxaca capital se oía el telar. «Mateo, "
        "Tomás entró a la prepa abierta. Saca nueves. Quiere estudiar derecho, dice que para meter a la cárcel "
        "a los que lo engañaron.» Mateo no pudo hablar durante un rato. «Papá, ¿estás llorando?» "
        "«Es la sierra, mi niña. Hace mucho viento.»")),
)

mision(
    titulo="Águila caída", lugar="La Barranca del Tigre, Guerrero", fecha="11 de mayo de 2022", mapa="barranca",
    hora="noche", inicio=dict(tipo="paracaidas", en="puesto", altura=350), mirar="helicoptero_caido",
    aliados=dict(nombres=["sombra"], n=3),
    grupos=[G("cerco", 14, "helicoptero_caido", "rondador", "elite",
              rehenes=dict(n=3, nombres=["rocio", "Sgto. Ibarra", "Cabo Núñez"], estilo="soldado", murcielago=True)),
            G("monte", 8, "mirador", "rondador", "gavilla")],
    briefing=("El helicóptero de otro equipo de Murciélagos, con la Sargento Rocío Méndez, fue derribado en la "
              "barranca. Están heridos y cercados junto a los restos. Sin apoyo aéreo cercano: salta, llega y "
              "sácalos. Nadie más puede llegar a tiempo."),
    fases=[
        F("paracaidas", "Salta sobre el puesto", en="puesto"),
        F("ir", "Corre hacia el sitio del derribo", en="helicoptero_caido", radio=25, dlg=[
            ("sombra", "Igual que hace cuatro años, ¿no, Santiago? Esta barranca nos quiere."),
            ("mateo", "Esta vez no se nos queda nadie, mi capitán."),
        ]),
        F("eliminar", "Rompe el cerco", tag="cerco", minimo=0.8),
        F("rescatar", "Libera a los Murciélagos heridos (mantén E)",
          fin_dlg=[("rocio", "Tardaste, oaxaqueño. Ya me estaba aburriendo.")]),
        F("defender", "Resiste hasta que llegue el helicóptero", en="helicoptero_caido", tiempo=100,
          oleadas=dict(desde=["mirador", "barranca", "cueva"], n=4, cada=18, fac="elite")),
        F("extraer", "Sube a los heridos al helicóptero", en="helicoptero_caido",
          fin_dlg=[("piloto", "Águila 3. Hace cuatro años los saqué de aquí mismo. Suban, que me estoy haciendo viejo.")]),
    ],
    despues=dict(titulo="Diario de Mateo", texto=(
        "«Rocío me contó en el helicóptero que tiene dos hijos en Fresnillo. Que se metió a esto porque mataron "
        "a su hermano por no pagar cuota de su tortillería. Todos aquí tenemos a alguien. Por eso no nos "
        "rendimos. Por eso, también, a veces nos equivocamos. Hay que tener cuidado con el odio. "
        "Ramírez lo decía.»")),
)

mision(
    titulo="Puerto rojo", lugar="Puerto Ventura, Michoacán", fecha="30 de junio de 2022", mapa="puerto", hora="noche",
    inicio=dict(tipo="paracaidas", en="playa", altura=360), mirar="bodega_norte",
    aliados=dict(nombres=["sombra", "rocio"], n=4),
    grupos=[G("bodega", 12, "bodega_norte", "guardian", "elite",
              capo=dict(nombre="El Contador", huida="barco", vivo=True)),
            G("patio", 12, "contenedores", "rondador", "elite"), G("grua", 6, "grua", "guardian", "cartel")],
    briefing=("El Contador lava el dinero del Tecolote: empresas fantasma, constructoras, casas de cambio. Esta "
              "noche cierra un trato en la bodega norte. Salto sobre la playa y captura viva. Sin él, el "
              "Tecolote no puede pagar a nadie."),
    fases=[
        F("paracaidas", "Salta sobre la playa", en="playa"),
        F("ir", "Infíltrate hasta los contenedores", en="contenedores", radio=20),
        F("capturar", "Captura vivo a El Contador", fin_dlg=[
            ("contador", "Ustedes no entienden. El Tecolote tiene a medio gobierno. Me van a soltar en una semana."),
            ("sombra", "Por eso no lo vamos a entregar a medio gobierno. Lo vamos a entregar a la otra mitad."),
        ]),
        F("extraer", "Extracción en la playa", en="playa",
          spawn=[G("contra", 10, "aduana", "cazador", "elite")]),
    ],
    despues=dict(titulo="La lista", texto=(
        "La computadora del Contador tenía nombres: jueces, policías, un diputado, el agente de tránsito de "
        "Reynosa. Y una transferencia mensual «para el apoyo de la causa del monte», al Comandante Ernesto, "
        "hasta el día de su captura. Mateo pensó en Don Severiano y en la tregua. "
        "Habían tenido razón: el problema nunca fue el monte.")),
)

mision(
    titulo="Misión suicida", lugar="Guadalajara, Jalisco", fecha="14 de agosto de 2022", mapa="ciudad", hora="noche",
    inicio="base", mirar="estacionamiento", aliados=dict(nombres=["sombra", "rocio"], n=2),
    grupos=[G("estac", 14, "estacionamiento", "guardian", "elite",
              rehenes=dict(n=1, nombres=["periodista"], estilo="mujer")),
            G("bodegas", 12, "bodegas", "guardian", "elite"), G("calles", 10, "gasolinera", "rondador", "cartel"),
            G("plaza", 8, "plaza", "rondador", "cartel")],
    briefing=("La periodista Andrea Ríos publicó la lista del Contador. El Alacrán la secuestró y la tiene en un "
              "estacionamiento de Guadalajara rodeado por medio centenar de sicarios. No hay tiempo para un "
              "operativo grande: van cuatro Murciélagos. El Estado Mayor la llamó «misión suicida»."),
    fases=[
        F("dialogo", "Prepárate", dlg=[
            ("sombra", "Cuatro contra cincuenta. Si alguien quiere quedarse, no lo voy a juzgar."),
            ("rocio", "Mis hijos van a leer lo que ella escriba algún día. Yo voy."),
            ("mateo", "Yo también, mi capitán."),
        ]),
        F("ir", "Avanza hacia el estacionamiento por las calles", en="gasolinera", radio=25),
        F("eliminar", "Toma el estacionamiento", tag="estac", minimo=0.85),
        F("rescatar", "Libera a Andrea Ríos (mantén E)"),
        F("extraer", "Sácala hasta la base", en="base", heli=False,
          spawn=[G("caza1", 10, "plaza", "cazador", "elite"), G("caza2", 8, "mercado", "cazador", "cartel")],
          fin_dlg=[("periodista", "¿Cómo se llaman? Quiero escribir sus nombres."),
                   ("sombra", "No tenemos nombre, señorita. Escriba los de ellos. Los que no regresaron.")]),
    ],
    despues=dict(titulo="La portada", texto=(
        "La crónica de Andrea Ríos salió en portada: «Los que no tienen nombre». No mencionaba a nadie. "
        "Hablaba de un soldado mixteco que llevaba en el chaleco un dibujo hecho por una niña: un soldado con "
        "un corazón enorme. Doña Esperanza la leyó en voz alta tres veces. A la tercera, Lucía entendió y se "
        "puso a llorar en la cocina.")),
)

mision(
    titulo="Bajo el desierto", lugar="Pueblo fronterizo, Sonora", fecha="5 de octubre de 2022", mapa="pueblo",
    hora="noche", inicio=dict(tipo="paracaidas", en="arroyo", altura=380), mirar="yonke",
    aliados=dict(nombres=["sombra", "rocio"], n=4),
    grupos=[G("yonke", 14, "yonke", "guardian", "elite"), G("pueblo", 12, "plaza", "rondador", "elite"),
            G("cantina", 8, "cantina", "guardian", "cartel")],
    briefing=("El Alacrán reabrió el túnel de Sonora, más grande y con rieles. Por ahí entra el dinero en efectivo "
              "que mantiene vivo al Tecolote. Salto nocturno sobre el arroyo seco y destrucción del túnel."),
    fases=[
        F("paracaidas", "Salta sobre el arroyo seco", en="arroyo"),
        F("eliminar", "Asalta el yonke", tag="yonke", minimo=0.8),
        F("destruir", "Destruye el túnel y la bodega", claves=["yonke", "cantina"],
          spawn=[G("respuesta", 10, "panteon", "cazador", "elite")],
          fin_dlg=[("rocio", "Mateo, ¿qué haces en el panteón?"),
                   ("mateo", "Saludo a mi papá. Cruz catorce. Ahorita te alcanzo.")]),
    ],
    despues=dict(titulo="Diario de Mateo", texto=(
        "«Le conté a mi papá, en la cruz catorce, que Itzel ya corre, que Tomás estudia y que mamá teje "
        "murciélagos. Le conté del Chapulín y de Ramírez. Le dije que pronto voy a ir por el hombre que "
        "manda en todo esto. Le pedí que me cuide. Rocío me esperó en la camioneta sin decir nada.»")),
)

mision(
    titulo="Tormenta sobre la sierra", lugar="Sierra de Sinaloa", fecha="2 de diciembre de 2022", mapa="sierra",
    hora="tormenta", inicio=dict(tipo="paracaidas", en="plantio", altura=420), mirar="torre",
    aliados=dict(nombres=["sombra", "rocio"], n=5),
    grupos=[G("torre", 10, "torre", "guardian", "elite"), G("cabanas", 12, "cabanas", "guardian", "elite"),
            G("lab", 10, "laboratorio", "guardian", "cartel"), G("monte", 8, "vado", "rondador", "elite")],
    briefing=("Para el asalto final al Mirador hace falta cielo limpio. El Tecolote tiene en esta sierra lanzacohetes "
              "y una torre de radio que avisa de cualquier helicóptero. Salta en plena tormenta, destruye la torre, "
              "el laboratorio y el depósito de las cabañas."),
    fases=[
        F("paracaidas", "Salta en la tormenta", en="plantio"),
        F("destruir", "Destruye la torre, el laboratorio y el depósito de las cabañas",
          claves=["torre", "laboratorio", "cabanas"],
          spawn=[G("caza", 8, "rancho", "cazador", "elite")],
          dlg=[("sombra", "Tres objetivos, una tormenta y nadie que nos ayude. Como me gusta.")],
          fin_dlg=[("radio", "Centauro: el cielo está limpio. Mañana en la noche: operación Mirador.")]),
        F("extraer", "Extracción en el rancho", en="rancho"),
    ],
    despues=dict(titulo="La víspera", texto=(
        "La noche antes del asalto, cada Murciélago grabó un video «por si acaso». Rocío le habló a sus hijos. "
        "Sombra no grabó nada. Mateo grabó tres minutos: le pidió a Itzel que no deje el dibujo, a Tomás que "
        "termine la carrera, a su mamá que siga tejiendo, y a Lucía... a Lucía le cantó, desafinado, la canción "
        "que bailaron en su boda en la plaza de San Isidro.")),
)

mision(
    titulo="Operación Mirador", lugar="Rancho El Mirador, Sinaloa", fecha="3 de diciembre de 2022", mapa="rancho",
    hora="noche", inicio=dict(tipo="paracaidas", en="lz", altura=400), mirar="porton",
    aliados=dict(nombres=["sombra", "rocio"], n=7),
    grupos=[G("torre_n", 6, "torre_n", "guardian", "elite"), G("torre_s", 6, "torre_s", "guardian", "elite"),
            G("porton", 10, "porton", "guardian", "elite"), G("patio", 12, "alberca", "rondador", "elite"),
            G("mansion", 14, "mansion", "guardian", "elite"), G("cuadras", 8, "caballerizas", "rondador", "cartel")],
    briefing=("La operación más importante de la década. Asalto al rancho El Mirador para capturar al Tecolote. "
              "Salto nocturno, neutralización de las torres, ruptura del portón y asalto a la mansión. "
              "Según los planos, si el Tecolote se siente acorralado, huirá por el túnel."),
    fases=[
        F("paracaidas", "Salta sobre la zona de aterrizaje", en="lz", dlg=[
            ("sombra", "Murciélagos: esta es la que cuenta. Por los que no están."),
        ]),
        F("eliminar", "Neutraliza las torres de vigilancia", tags=["torre_n", "torre_s"], minimo=0.8),
        F("eliminar", "Rompe el portón", tag="porton", minimo=0.8),
        F("eliminar", "Asalta la mansión", tags=["mansion", "patio"], minimo=0.8, dlg=[
            ("rocio", "¡La mansión es un laberinto! ¡Cuarto por cuarto!"),
        ]),
        F("ir", "Entra al despacho del Tecolote", en="despacho",
          fin_dlg=[("mateo", "El despacho está vacío. El café todavía está caliente."),
                   ("sombra", "Se fue por el túnel. Santiago, Méndez: tras él. ¡Ya!")]),
    ],
    despues=dict(titulo="El túnel", texto=(
        "Ochenta metros de túnel con luz eléctrica, aire acondicionado y una imagen de la Santa Muerte cada diez "
        "pasos. Al fondo, la salida, y afuera, el sonido de un motor de avioneta calentando en la pista. "
        "El amanecer empezaba a pintar la sierra.")),
)

mision(
    titulo="El Tecolote", lugar="Rancho El Mirador, Sinaloa", fecha="4 de diciembre de 2022", mapa="rancho",
    hora="amanecer", inicio="tunel_salida", mirar="pista", aliados=dict(nombres=["sombra", "rocio"], n=5),
    grupos=[G("escolta", 14, "pista", "guardian", "elite",
              capo=dict(nombre="El Tecolote", huida="helipuerto", vivo=True, sombrero=(25, 22, 20))),
            G("salas", 8, "pista", "rondador", "elite", capo=None),
            G("ultimos", 10, "mirador", "rondador", "elite")],
    briefing=("El Tecolote llegó a la pista: su avioneta está lista y su escolta personal lo protege. El Güero Salas "
              "está con él. Captúralo vivo antes de que llegue al helicóptero. Esta es la última misión."),
    fases=[
        F("capturar", "Captura vivo a El Tecolote", dlg=[
            ("tecolote", "¡Mátenlos! ¡Un millón por cada guacho! ¡Dos por el oaxaqueño!"),
            ("sombra", "Santiago, es tuyo. Vivo. Que lo vea un juez. Que lo vea todo el país."),
        ], fin_dlg=[
            ("tecolote", "¿Sabes cuántos como tú he comprado, sargento? ¿Cuánto quieres?"),
            ("mateo", "Quiero que mi hija pueda ir a la milpa. Usted no tiene con qué pagar eso."),
            ("mateo", "Aurelio Barrera, queda detenido. En nombre de Ramírez, de Vázquez, de Efraín Jiménez... y de mi papá."),
        ]),
        F("eliminar", "Acaba con la escolta del Tecolote", tags=["escolta", "salas", "ultimos"], minimo=0.8),
        F("extraer", "Lleva al detenido al helicóptero", en="helipuerto",
          fin_dlg=[("piloto", "Águila 3 a Centauro: paquete a bordo. Repito: el Tecolote va a bordo."),
                   ("radio", "Centauro a Murciélagos... Bien hecho. Vuelvan a casa."),
                   ("rocio", "Ya oíste, oaxaqueño. A casa.")]),
    ],
    despues=dict(titulo="Epílogo · Día de Muertos", texto=(
        "Noviembre de 2023. San Isidro del Cerro. La neblina sube del barranco como siempre. En el altar de la "
        "casa de los Santiago hay cempasúchil, pan, mezcal y cuatro fotos: un hombre de bigote que cruzó el "
        "desierto en 2004; un sargento de cara dura llamado Abundio Ramírez; un muchacho flaco con un sombrero "
        "de charro; y un soldado de Tlaxcala al que le gustaba cantar. Tomás, en segundo semestre de derecho, "
        "acomoda las velas. Doña Esperanza teje un murciélago. Itzel, de once años, corre por la milpa sin que "
        "le duela el pecho. Lucía toma de la mano a Mateo, que sigue siendo Murciélago, pero que esta noche "
        "es solamente un hijo del cerro que regresó. Como lo prometió. Porque tuvo mucho miedo.\n\n"
        "— FIN —")),
)
