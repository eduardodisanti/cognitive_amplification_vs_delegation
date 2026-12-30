# Referencia para tu reproducción en NetLogo

Corrida de referencia: NetLogo 7.0.4, experimento `tabla1` de
`cognitive-amplification-corregido.nlogox`, 144 corridas
(4 regímenes × Q_A 0,7/0,8/0,9 × semillas 1–12), resultados en
`tabla1-netlogo-7.0.4.csv`. Medias sobre las 12 semillas de cada celda:

| régimen | Q_A | CAI* | retained | Q_H eval | Q_HA eval |
|---|---|---|---|---|---|
| delegacion_total | 0,7 | 0,000 | 0,481 | 0,365 | 0,701 |
| delegacion_total | 0,8 | 0,000 | 0,481 | 0,365 | 0,801 |
| delegacion_total | 0,9 | 0,000 | 0,481 | 0,365 | 0,897 |
| minimal_ai | 0,7 | 0,000 | 1,187 | 0,841 | 0,841 |
| minimal_ai | 0,8 | 0,000 | 1,187 | 0,841 | 0,841 |
| minimal_ai | 0,9 | −0,063 | 1,187 | 0,841 | 0,841 |
| mixto | 0,7 | +0,013 | 1,047 | 0,748 | 0,758 |
| mixto | 0,8 | −0,011 | 1,047 | 0,747 | 0,791 |
| mixto | 0,9 | −0,082 | 1,047 | 0,747 | 0,824 |
| verificacion | 0,7 | +0,072 | 1,110 | 0,789 | 0,846 |
| verificacion | 0,8 | +0,085 | 1,111 | 0,789 | 0,868 |
| verificacion | 0,9 | −0,008 | 1,111 | 0,789 | 0,890 |

## Cómo comprobar tu corrida

Exporta tu BehaviorSpace a CSV y compáralo con la referencia:

```
python3 comparar-reproduccion-netlogo.py tabla1-netlogo-7.0.4.csv tu-corrida.csv
```

Compara las 12 celdas en las 12 métricas numéricas (medias por celda) con
tolerancia ±0,01 por defecto (`--tol` para cambiarla) y dice PASS/FAIL por
celda, con la peor métrica cuando algo se sale. Probado contra la propia
referencia (PASS en las 12) y contra una copia perturbada en +0,05 en
`cai-star` de verificación (FAIL en esas 3 celdas, como debe ser).

O simplemente pásame tu CSV por aquí y lo comparo yo.
