# Prueba N°1

Este directorio contiene el desarrollo reproducible de los cuatro ejercicios de la Parte II y el anteproyecto. Hay un notebook explicativo por ejercicio, ejecuta E1, E2, E3 y E4 en ese orden.

## Fuente y atribución

Se utiliza Banknote Authentication, UCI Machine Learning Repository, conjunto 267. El archivo original está en `Datos/Raw/data_banknote_authentication.txt` y no se modifica. Fue obtenido el 25-11-2026 a las 15:17.
UCI informa licencia CC BY 4.0; la atribución y las condiciones vigentes deben mantenerse al redistribuir. La semántica de las etiquetas numéricas 0/1 no se interpreta como “genuino o falsificado” porque la documentación consultada no establece esa correspondencia.

> Lohweg, V. (2012). *Banknote Authentication*. UCI Machine Learning Repository. https://doi.org/10.24432/C55P57

## Qué implementa cada ejercicio

- **E1:** MLP d–h–1 propio en `Scripts/modelo_mlp.py`, escrito con la biblioteca estándar de Python, activación `tanh` en la capa oculta, salida sigmoide, BCE estable, backpropagation, descenso de gradiente full-batch y verificación numérica de gradientes. La prueba de gradientes y la sanidad sintética no sustituyen la evaluación empírica.
- **E2:** carga y control de calidad sin borrar/imputar incidencias. IDs, particiones estratificadas aproximadamente 60/20/20 y escalado ajustado solo con train. Manifiesto, tablas persistidas y tres visualizaciones. Las filas exactamente duplicadas de la misma clase se conservan, pero se mantienen dentro de una sola partición para reducir fuga entre train y test.
- **E3:** `MLPClassifier` con los mismos IDs, particiones, características escaladas, clase positiva y umbral de E1. La configuración queda fijada antes de evaluar test; se informa variación en cinco semillas.
- **E4:** prototipo local ejecutable que valida predicciones, aplica un umbral de decisión, persiste registros y métricas en SQLite y genera un reporte, un gráfico y un log. Cambiar `--threshold` permite repetir el flujo con una política de decisión distinta.

Las divisiones y la configuración se comparten para que la comparación sea interpretable. El test no se usa para seleccionar hiperparámetros. La variación entre semillas describe estabilidad bajo estas ejecuciones, no garantiza generalización.

## Salidas generadas

- `Datos/Processed/`: tablas con IDs/particiones, datos escalados y el manifiesto JSON con calidad y parámetros del escalador.
- `Resultados/E1/` y `Resultados/E3/`: predicciones, métricas, configuración, tiempos, pérdidas y registro de advertencias de convergencia.
- `Resultados/Figuras/`: distribuciones/relaciones, curvas de pérdida, matrices de confusión y comparación de modelos.
- `Resultados/E4/`: base SQLite, reportes, log y visualizaciones del prototipo.

Los tiempos reportados son mediciones locales de esta ejecución, pero no implican una comparación general de rendimiento..

## Diseño comercial equivalente (documental no desplegado)

```mermaid
flowchart LR
    UCI[Fuente abierta] --> B[Azure Blob Storage: zona de datos]
    B --> ADF[Azure Data Factory: movimiento y orquestación]
    ADF --> AML[Azure Machine Learning: pipeline de entrenamiento]
    AML --> SQL[Azure SQL Database: resultados tabulares]
    SQL --> PBI[Power BI: consulta y visualización]
```

| Responsabilidad | Prototipo libre local | Posible componente Azure |
|---|---|---|
| Archivos fuente y salidas | CSV en el repositorio | Blob Storage |
| Orquestar movimiento/transformación | Scripts Python ejecutados localmente | Azure Data Factory |
| Preparar y entrenar modelos | Python, MLP propio y scikit-learn | Azure Machine Learning |
| Persistir resultados consultables | SQLite | Azure SQL Database |
| Consultar y visualizar | Pandas y Matplotlib | Power BI |

Es una asignación por responsabilidades, no una equivalencia funcional exacta. Para 1.372 registros y una demostración académica, la opción local es más simple y evita servicios facturables..

Documentación oficial consultada:

- [UCI — Banknote Authentication](https://archive.ics.uci.edu/dataset/267)
- [Azure Blob Storage](https://learn.microsoft.com/en-us/azure/storage/blobs/storage-blobs-introduction)
- [Azure Data Factory](https://learn.microsoft.com/en-us/azure/data-factory/introduction)
- [Azure Machine Learning pipelines](https://learn.microsoft.com/en-us/azure/machine-learning/concept-ml-pipelines?view=azureml-api-2)
- [Azure SQL Database](https://learn.microsoft.com/en-us/azure/azure-sql/database/sql-database-paas-overview?view=azuresql)
- [Power BI](https://learn.microsoft.com/en-us/power-bi/fundamentals/power-bi-overview)

# Índice de entrega (Primera Prueba)

| Qué | Archivo |
|---|---|
| Informe de ejercicios E1–E4 (PDF) | [`Informes/Ejercicios/informe_ejercicios.pdf`](./Informes/Ejercicios/informe_ejercicios.pdf) |
| Informe de ejercicios (fuente LaTeX) | [`Informes/Ejercicios/informe_ejercicios.tex`](./Informes/Ejercicios/informe_ejercicios.tex) |
| Anteproyecto (PDF) | [`Informes/Anteproyecto/anteproyecto.pdf`](./Informes/Anteproyecto/anteproyecto.pdf) |
| Anteproyecto (fuente LaTeX) | [`Informes/Anteproyecto/anteproyecto.tex`](./Informes/Anteproyecto/anteproyecto.tex) |
| Presentación Parte II (PDF / editable) | [`Presentaciones/Primera_Prueba_Parte_II.pdf`](./Presentaciones/Primera_Prueba_Parte_II.pdf) · [`.pptx`](./Presentaciones/Primera_Prueba_Parte_II.pptx) |
| Presentación anteproyecto (PDF / editable) | [`Presentaciones/Anteproyecto.pdf`](./Presentaciones/Anteproyecto.pdf) · [`.pptx`](./Presentaciones/Anteproyecto.pptx) |
| Generador de las presentaciones | [`Presentaciones/construir_presentaciones.py`](./Presentaciones/construir_presentaciones.py) |
| E1 red propia | [`Scripts/modelo_mlp.py`](./Scripts/modelo_mlp.py) · [`Notebooks/Ejercicio1.ipynb`](./Notebooks/Ejercicio1.ipynb) |
| E1 análisis de sensibilidad (solo validación) | [`Scripts/sensibilidad_e1.py`](./Scripts/sensibilidad_e1.py) |
| E2 ETL | [`Scripts/workflow.py`](./Scripts/workflow.py) (`run_e2`) · [`Notebooks/Ejercicio2.ipynb`](./Notebooks/Ejercicio2.ipynb) |
| E3 comparación | [`Scripts/workflow.py`](./Scripts/workflow.py) (`run_e3`) · [`Notebooks/Ejercicio3.ipynb`](./Notebooks/Ejercicio3.ipynb) |
| E4 prototipo | [`Scripts/prototipo_analitico.py`](./Scripts/prototipo_analitico.py) · [`Notebooks/Ejercicio4.ipynb`](./Notebooks/Ejercicio4.ipynb) |
| Pruebas automáticas (7) | [`Tests/test_ejercicios.py`](./Tests/test_ejercicios.py) |
| Datos brutos y procesados | [`Datos/Raw/`](./Datos/Raw/) · [`Datos/Processed/manifest.json`](./Datos/Processed/manifest.json) |
| Resultados y figuras | [`Resultados/`](./Resultados/) |
| Licencia de datos | [`LICENSE-DATOS.md`](./LICENSE-DATOS.md) |
| Fuentes de datos y herramientas | [`referencias.md`](./referencias.md) |
| Evidencia del entorno (Guía 1) | [`../Guia1/Evidencia/`](../Guia1/Evidencia/) |

## Cómo reproducir

```bash
python -m venv .venv
# Windows: .venv\Scripts\Activate.ps1   ·   macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
python Prueba1_y_Anteproyecto/Scripts/workflow.py              # E2 -> E1 -> E3
python Prueba1_y_Anteproyecto/Scripts/sensibilidad_e1.py       # diagnóstico E1 (validación)
python -m unittest discover -s Prueba1_y_Anteproyecto/Tests -v
python Prueba1_y_Anteproyecto/Scripts/prototipo_analitico.py --predictions Prueba1_y_Anteproyecto/Resultados/predicciones_e3_seed_42.csv --output-dir Prueba1_y_Anteproyecto/Resultados/E4 --threshold 0.5
```

Semillas: partición 42; inicialización 11, 23, 42, 57 y 89. Verificado en Windows 11 (Python 3.14) y macOS (Python 3.12) con métricas idénticas.

## Autoría

Implementación de E1–E4, pruebas y notebooks: Gianfranco Giannoni. Verificación de reproducibilidad, análisis de sensibilidad, informes, anteproyecto y presentaciones: Claudia Cancino. El uso de herramientas de IA se declara en cada informe.
