"""Prueba de lectura de cifras: corre antes de cada producción. Si una regla se rompe, la producción no gasta créditos."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from voz import preparar, revisar_lectura

CASOS = {
    "casi 181.000 hurtos": "casi ciento ochenta y un mil hurtos",
    "21.000 personas": "veintiún mil personas",
    "31 víctimas": "treinta y una víctimas",
    "21 municipios": "veintiún municipios",
    "201 casos": "doscientos un casos",
    "1 de cada 4": "uno de cada cuatro",
    "31 % de los casos": "treinta y uno por ciento de los casos",
    "41 mujeres": "cuarenta y una mujeres",
    "1 persona": "una persona",
    "7,2 % menos": "siete coma dos por ciento menos",
    "0,05 %": "cero coma cero cinco por ciento",
    "en 2023.": "en dos mil veintitrés.",
    "+40,2 %": "más cuarenta coma dos por ciento",
    "1.500.000 pesos": "un millón quinientos mil pesos",
    "2.021.000 denuncias": "dos millones veintiún mil denuncias",
    "91 días": "noventa y un días",
    "32 °C": "treinta y dos grados",
}
fallas = [(t, preparar(t)[1], e) for t, e in CASOS.items() if preparar(t)[1] != e]
fallas += [(t, preparar(t)[1], "sin alertas") for t in CASOS if revisar_lectura(preparar(t)[1])]
for f in fallas:
    print("FALLA:", f)
print(f"{len(CASOS) - len(fallas)}/{len(CASOS)} lecturas correctas")
sys.exit(1 if fallas else 0)
