/**
 * Lo importan los tests de las pantallas con gráficos: carga Recharts antes de que
 * empiecen. Es grande y, con muchos archivos de test a la vez, su primera carga puede
 * parar la página más de los 3 segundos que espera `findBy…` (entrada 97).
 */
import 'recharts'
