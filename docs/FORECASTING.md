# Estimación de ventas: evaluación

Informe generado por `backend/scripts/forecast_experiment.py` (mejora 12, D112). No editar a mano: se reescribe al ejecutar el script.

- **Datos:** sintéticos. 20 series de cada tipo, de 48 meses, con semilla fija. Base de 10.000 al mes, ruido multiplicativo del 8 % (30 % en «muy irregular»), temporada con el máximo en diciembre, crecimiento del 1 % al mes en «creciente» y caída a la mitad en el mes 35 en «corte brusco».
- **Cómo se mide:** origen móvil. Parado en cada mes desde el 24, cada método estima los 3 siguientes mirando solo lo anterior, y se compara con lo que vino. La cifra es la mediana del error sobre lo real.

## Error de cada método (menos es mejor)

| Serie | Mismo mes del año anterior | **Con crecimiento reciente (la usada)** | Media de los últimos 12 meses | Holt-Winters |
|---|---:|---:|---:|---:|
| Temporada estable | 7,4 % | 8,1 % | 14,2 % | 7,2 % |
| Temporada creciente | 11,8 % | 8,1 % | 11,0 % | 7,2 % |
| Sin temporada | 6,9 % | 7,7 % | 5,1 % | 6,8 % |
| Corte brusco | 60,1 % | 29,5 % | 27,8 % | 12,3 % |
| Muy irregular | 27,6 % | 31,0 % | 23,4 % | 24,4 % |

## El margen

Se calcula como en la aplicación, con los errores pasados de cada momento, y se cuenta cuántas veces lo real cayó dentro. Se busca un 80 %.

| Serie | Lo real dentro del margen |
|---|---:|
| Temporada estable | 78,4 % |
| Temporada creciente | 83,4 % |
| Sin temporada | 80,1 % |
| Corte brusco | 47,5 % |
| Muy irregular | 78,3 % |

## Qué se decide

- **Se usa la cuenta con crecimiento reciente**, que es la elegida: parte del mismo mes del año anterior y cualquiera puede rehacerla a mano.
- **Holt-Winters acierta más con estos datos**, en los cinco tipos de serie y sobre todo tras un corte brusco. Aun así no se adopta: no parte del mismo mes del año anterior (la regla elegida por el usuario), los datos inventados tienen justo la forma que él supone (nivel por temporada), lo que le favorece, y no hay datos reales de más de 24 meses con los que confirmarlo. Con una tienda real de 3 años o más conviene repetir la comparación.
- La media de los últimos 12 meses ignora la temporada: se descarta.
- Corregir por el crecimiento ayuda cuando hay tendencia; sin ella añade algo de ruido frente a repetir el mismo mes.

## Límites

- Tras un corte brusco el margen abarca mucho menos del 80 %: no hay que fiarse de él en los meses siguientes a un cambio grande.
- Son datos inventados: no dicen cuánto acertará con una tienda real. Para eso está el error que la pantalla mide con los datos de cada empresa.
- Online Retail solo tiene 12 meses, así que no se puede evaluar con datos públicos del proyecto.
- Tras un corte brusco (cierre, obra, cambio de local) tarda hasta un año en ajustarse, y el margen solo se ensancha cuando el error ya se ha visto.
- El mismo mes del año anterior lo arrastra todo: una venta excepcional se repite en la estimación.
- No sabe de fiestas que cambian de mes, como la Semana Santa, ni de campañas.
- Con 24 meses justos, las pruebas con el pasado se hacen con menos historia de la que se usa al estimar.
