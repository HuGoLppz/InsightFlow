# Segmentación de clientes con K-Means: experimento

Informe generado por `backend/scripts/segment_experiment.py` (tarea 5.3, decisión D30). No editar a mano: se reescribe al ejecutar el script.

- **Empresa:** Empresa de demostración.
- **Periodo:** del 10/12/2010 al 09/12/2011, en la zona horaria Europe/Madrid.
- **Generado:** 17/12/2026 14:59 UTC, en 6,3 s.
- **Clientes:** los que entran en el RFM (D28 y D29): identificados, con alguna venta en el periodo y ventas netas positivas.
- **Variables (D30):** log(1 + recencia en días), log(pedidos) y log(ventas netas), cada una con media 0 y desviación típica 1.
- **K-Means:** scikit-learn, 10 puntos de partida por semilla. Los grupos salen de la semilla 0; la estabilidad compara esa semilla con las semillas 1, 2, 3, 4 (índice de Rand ajustado: 1 = mismos grupos).
- **Silueta:** de −1 a 1. Cuanto más alta, más separados están los grupos; por debajo de 0,25 apenas hay estructura.
- **Grupos:** numerados por su valor mediano, de menor a mayor. Se describen con lo observado, sin nombres comerciales (`InsightFlow.md` §7.5). Cada medida se da como mediana, con el mínimo y el máximo entre paréntesis.

## GBP

- **Clientes segmentados:** 4.245.
- **Cobertura:** el 85,0 % de las ventas netas tiene cliente identificado (D29).

### Variables antes de estandarizar

| Variable | Media | Desviación típica | Mínimo | Máximo |
|---|---:|---:|---:|---:|
| log(1 + recencia) | 3,763 | 1,368 | 0,000 | 5,900 |
| log(pedidos) | 0,926 | 0,892 | 0,000 | 5,247 |
| log(ventas netas) | 6,546 | 1,247 | 1,065 | 12,537 |

### Evaluación de 2 a 8 grupos

| Grupos | Inercia | Silueta | Estabilidad |
|---:|---:|---:|---:|
| 2 | 6260,1 | 0,431 | 1,000 |
| 3 | 4762,1 | 0,340 | 0,995 |
| 4 | 3859,7 | 0,334 | 0,998 |
| 5 | 3290,8 | 0,307 | 0,847 |
| 6 | 2833,5 | 0,311 | 0,989 |
| 7 | 2548,5 | 0,309 | 0,991 |
| 8 | 2344,7 | 0,290 | 0,785 |

### 2 grupos

| Grupo | Clientes | % | Recencia (días) | Pedidos | Ventas netas (GBP) |
|---:|---:|---:|---|---|---|
| 1 | 2.516 | 59,3 | 95 (0 – 364) | 1 (1 – 9) | 338,23 (2,90 – 9.338,38) |
| 2 | 1.729 | 40,7 | 16 (0 – 275) | 5 (1 – 190) | 1.853,13 (191,17 – 278.571,62) |

### 3 grupos

| Grupo | Clientes | % | Recencia (días) | Pedidos | Ventas netas (GBP) |
|---:|---:|---:|---|---|---|
| 1 | 1.864 | 43,9 | 137 (0 – 364) | 1 (1 – 6) | 275,01 (2,90 – 3.096,00) |
| 2 | 1.646 | 38,8 | 33 (0 – 306) | 3 (1 – 12) | 974,29 (102,45 – 39.619,50) |
| 3 | 735 | 17,3 | 8 (0 – 163) | 9 (2 – 190) | 3.411,69 (496,84 – 278.571,62) |

### 4 grupos

| Grupo | Clientes | % | Recencia (días) | Pedidos | Ventas netas (GBP) |
|---:|---:|---:|---|---|---|
| 1 | 1.531 | 36,1 | 172 (30 – 364) | 1 (1 – 6) | 286,79 (3,75 – 2.917,32) |
| 2 | 743 | 17,5 | 18 (0 – 56) | 2 (1 – 7) | 375,42 (2,90 – 3.861,00) |
| 3 | 1.248 | 29,4 | 50 (7 – 315) | 4 (1 – 16) | 1.241,27 (230,70 – 39.619,50) |
| 4 | 723 | 17,0 | 7 (0 – 89) | 9 (3 – 190) | 3.348,48 (707,07 – 278.571,62) |

### 5 grupos

| Grupo | Clientes | % | Recencia (días) | Pedidos | Ventas netas (GBP) |
|---:|---:|---:|---|---|---|
| 1 | 1.080 | 25,4 | 217 (64 – 364) | 1 (1 – 6) | 254,02 (3,75 – 1.945,68) |
| 2 | 879 | 20,7 | 33 (0 – 84) | 1 (1 – 4) | 307,76 (2,90 – 1.457,55) |
| 3 | 1.092 | 25,7 | 66 (21 – 333) | 3 (1 – 12) | 1.124,05 (213,86 – 39.619,50) |
| 4 | 690 | 16,3 | 10 (0 – 26) | 4 (1 – 10) | 1.163,89 (191,17 – 6.977,04) |
| 5 | 504 | 11,9 | 8 (0 – 100) | 11 (3 – 190) | 4.633,70 (1.168,89 – 278.571,62) |

### 6 grupos

| Grupo | Clientes | % | Recencia (días) | Pedidos | Ventas netas (GBP) |
|---:|---:|---:|---|---|---|
| 1 | 928 | 21,9 | 227 (64 – 364) | 1 (1 – 6) | 221,32 (3,75 – 1.141,24) |
| 2 | 758 | 17,9 | 36 (0 – 88) | 1 (1 – 3) | 271,05 (2,90 – 1.457,55) |
| 3 | 943 | 22,2 | 85 (24 – 336) | 2 (1 – 9) | 799,90 (195,74 – 9.338,38) |
| 4 | 608 | 14,3 | 9 (0 – 29) | 3 (1 – 8) | 896,69 (156,23 – 3.861,00) |
| 5 | 672 | 15,8 | 29 (7 – 275) | 6 (2 – 18) | 2.375,43 (590,30 – 39.619,50) |
| 6 | 336 | 7,9 | 3,5 (0 – 38) | 14 (3 – 190) | 5.203,86 (1.168,89 – 278.571,62) |

### 7 grupos

| Grupo | Clientes | % | Recencia (días) | Pedidos | Ventas netas (GBP) |
|---:|---:|---:|---|---|---|
| 1 | 867 | 20,4 | 234 (64 – 364) | 1 (1 – 6) | 212,82 (3,75 – 846,72) |
| 2 | 706 | 16,6 | 40 (0 – 92) | 1 (1 – 3) | 249,18 (2,90 – 1.013,01) |
| 3 | 584 | 13,8 | 16 (0 – 49) | 3 (1 – 9) | 668,63 (102,45 – 3.861,00) |
| 4 | 833 | 19,6 | 99 (30 – 353) | 2 (1 – 9) | 773,03 (195,74 – 9.338,38) |
| 5 | 392 | 9,2 | 4,5 (0 – 14) | 6 (2 – 17) | 2.067,48 (476,58 – 12.393,70) |
| 6 | 647 | 15,2 | 33 (14 – 275) | 6 (2 – 18) | 2.201,05 (557,15 – 39.619,50) |
| 7 | 216 | 5,1 | 4 (0 – 42) | 18 (8 – 190) | 7.595,15 (1.168,89 – 278.571,62) |

### 8 grupos

| Grupo | Clientes | % | Recencia (días) | Pedidos | Ventas netas (GBP) |
|---:|---:|---:|---|---|---|
| 1 | 742 | 17,5 | 238,5 (56 – 364) | 1 (1 – 6) | 185,23 (3,75 – 494,64) |
| 2 | 682 | 16,1 | 43 (7 – 99) | 1 (1 – 3) | 259,76 (15,00 – 1.013,01) |
| 3 | 318 | 7,5 | 8 (0 – 24) | 2 (1 – 7) | 485,03 (2,90 – 3.861,00) |
| 4 | 653 | 15,4 | 151 (45 – 360) | 2 (1 – 5) | 642,81 (195,74 – 9.338,38) |
| 5 | 751 | 17,7 | 39 (11 – 189) | 3 (1 – 9) | 942,05 (230,70 – 6.207,67) |
| 6 | 416 | 9,8 | 7 (0 – 16) | 6 (2 – 17) | 1.903,59 (496,84 – 12.393,70) |
| 7 | 472 | 11,1 | 32 (10 – 275) | 7 (2 – 21) | 2.741,68 (901,20 – 39.619,50) |
| 8 | 211 | 5,0 | 4 (0 – 38) | 18 (8 – 190) | 7.610,25 (1.168,89 – 278.571,62) |
