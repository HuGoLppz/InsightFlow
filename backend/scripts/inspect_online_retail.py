"""Inspección exploratoria del dataset Online Retail (UCI).

Etapa 0 de InsightFlow: describe el archivo tal como viene, sin limpiarlo ni
transformarlo, y genera un informe Markdown con los hallazgos.

El informe no incluye identificadores de cliente: no hacen falta para
describir el archivo y así se evita publicar datos que podrían ser personales.

Uso (desde backend/ con el entorno virtual activado):

    python scripts/inspect_online_retail.py
    python scripts/inspect_online_retail.py --input RUTA.xlsx --output RUTA.md
"""

from __future__ import annotations

import argparse
import hashlib
import time
from datetime import datetime
from decimal import Decimal
from pathlib import Path

import openpyxl
import pandas as pd

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent
DEFAULT_INPUT = BACKEND_DIR / "sample-data" / "raw" / "Online Retail.xlsx"
DEFAULT_OUTPUT = REPO_ROOT / "docs" / "inspection" / "online_retail.md"

# Código de producto "normal": 5 dígitos, opcionalmente seguidos de letras (85123A).
STANDARD_STOCKCODE = r"\d{5}[A-Za-z]*"
NO_PREFIX = "(sin prefijo)"
WEEKDAYS_ES = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]


# --------------------------------------------------------------------------
# Formato
# --------------------------------------------------------------------------

def fmt_int(n) -> str:
    return f"{int(n):,}".replace(",", ".")


def fmt_num(x, decimals: int = 2) -> str:
    text = f"{float(x):,.{decimals}f}"
    return text.replace(",", "_").replace(".", ",").replace("_", ".")


def fmt_pct(part, total) -> str:
    return "0 %" if total == 0 else f"{fmt_num(100 * part / total)} %"


def md_table(headers: list[str], rows: list[list]) -> str:
    def cell(value) -> str:
        if value is None or (pd.api.types.is_scalar(value) and pd.isna(value)):
            return "—"
        return str(value).replace("|", "\\|").replace("\n", " ")

    lines = [
        "| " + " | ".join(headers) + " |",
        "|" + "|".join("---" for _ in headers) + "|",
    ]
    lines += ["| " + " | ".join(cell(v) for v in row) + " |" for row in rows]
    return "\n".join(lines)


class Report:
    def __init__(self) -> None:
        self.parts: list[str] = []

    def heading(self, level: int, text: str) -> None:
        self.parts.append(f"{'#' * level} {text}")

    def text(self, text: str) -> None:
        self.parts.append(text)

    def bullets(self, items: list[str]) -> None:
        self.parts.append("\n".join(f"- {item}" for item in items))

    def table(self, headers: list[str], rows: list[list]) -> None:
        self.parts.append(md_table(headers, rows))

    def render(self) -> str:
        return "\n\n".join(self.parts) + "\n"


# --------------------------------------------------------------------------
# Carga y columnas auxiliares
# --------------------------------------------------------------------------

def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load(path: Path) -> tuple[pd.DataFrame, list[str]]:
    workbook = openpyxl.load_workbook(path, read_only=True)
    sheets = workbook.sheetnames
    workbook.close()
    raw = pd.read_excel(path, sheet_name=0)
    return raw, sheets


def add_helper_columns(raw: pd.DataFrame) -> pd.DataFrame:
    """Columnas auxiliares para analizar. No modifican las originales."""
    df = raw.copy()
    df["invoice"] = raw["InvoiceNo"].astype(str).str.strip()
    prefix = df["invoice"].str.extract(r"^([A-Za-z]*)", expand=False)
    df["invoice_prefix"] = prefix.mask(prefix == "", NO_PREFIX)
    df["stock"] = raw["StockCode"].astype(str).str.strip()
    df["desc"] = raw["Description"].map(lambda v: v if pd.isna(v) else str(v))
    df["has_customer"] = raw["CustomerID"].notna()
    df["line_amount"] = raw["Quantity"] * raw["UnitPrice"]
    return df


def examples(df: pd.DataFrame, mask, limit: int = 8) -> list[list]:
    """Filas de ejemplo sin identificador de cliente."""
    rows = []
    for _, r in df[mask].head(limit).iterrows():
        rows.append([
            r["invoice"], r["stock"], r["desc"], r["Quantity"],
            r["UnitPrice"], r["InvoiceDate"], "sí" if r["has_customer"] else "no",
        ])
    return rows


EXAMPLE_HEADERS = ["InvoiceNo", "StockCode", "Description", "Quantity",
                   "UnitPrice", "InvoiceDate", "¿Cliente?"]


# --------------------------------------------------------------------------
# Secciones del informe
# --------------------------------------------------------------------------

def section_columns(rep: Report, raw: pd.DataFrame) -> None:
    n = len(raw)
    rep.heading(2, "1. Columnas")
    rows = []
    for col in raw.columns:
        s = raw[col]
        non_null = s.dropna()
        nulls = int(s.isna().sum())
        blanks = int(non_null.map(lambda v: isinstance(v, str) and v.strip() == "").sum())
        py_types = ", ".join(sorted({type(v).__name__ for v in non_null}))
        rows.append([col, str(s.dtype), py_types, fmt_int(nulls), fmt_pct(nulls, n),
                     fmt_int(blanks), fmt_int(s.nunique())])
    rep.table(["Columna", "dtype Pandas", "Tipos Python", "Nulos", "% nulos",
               "Textos vacíos", "Distintos"], rows)
    empty_rows = int(raw.isna().all(axis=1).sum())
    rep.text(f"Filas completamente vacías: **{fmt_int(empty_rows)}**.")


def section_invoice(rep: Report, df: pd.DataFrame) -> None:
    rep.heading(2, "2. InvoiceNo (documento)")
    rep.text(f"Documentos distintos: **{fmt_int(df['invoice'].nunique())}**.")

    rows = []
    for prefix, g in df.groupby("invoice_prefix"):
        sample = ", ".join(g["invoice"].drop_duplicates().head(3))
        rows.append([
            prefix, fmt_int(len(g)), fmt_int(g["invoice"].nunique()),
            fmt_int((g["Quantity"] < 0).sum()), fmt_int((g["Quantity"] > 0).sum()),
            fmt_int((g["UnitPrice"] < 0).sum()), fmt_int((g["UnitPrice"] == 0).sum()),
            fmt_int(g["has_customer"].sum()), sample,
        ])
    rep.text("Clasificación por prefijo alfabético del número de documento:")
    rep.table(["Prefijo", "Filas", "Documentos", "Qty < 0", "Qty > 0", "Precio < 0",
               "Precio = 0", "Con cliente", "Ejemplos"], rows)

    odd = ~df["invoice"].str.fullmatch(r"[A-Za-z]?\d{6}")
    rep.text(f"Números de documento que no siguen el patrón `[letra opcional] + 6 dígitos`: "
             f"**{fmt_int(odd.sum())}**.")
    if odd.any():
        rep.text("Valores: " + ", ".join(f"`{v}`" for v in df.loc[odd, "invoice"].unique()[:20]))


def section_quantity(rep: Report, df: pd.DataFrame) -> None:
    n = len(df)
    q = df["Quantity"]
    rep.heading(2, "3. Quantity")
    rep.bullets([
        f"Mínimo: {fmt_int(q.min())} · máximo: {fmt_int(q.max())} · mediana: {fmt_num(q.median(), 0)}",
        f"Negativas: **{fmt_int((q < 0).sum())}** ({fmt_pct((q < 0).sum(), n)})",
        f"Cero: **{fmt_int((q == 0).sum())}**",
    ])

    rep.heading(3, "Cantidades negativas según el prefijo del documento")
    cross = pd.crosstab(df["invoice_prefix"], q < 0)
    rows = [[p, fmt_int(cross.loc[p].get(False, 0)), fmt_int(cross.loc[p].get(True, 0))]
            for p in cross.index]
    rep.table(["Prefijo", "Qty ≥ 0", "Qty < 0"], rows)

    neg_no_prefix = (q < 0) & (df["invoice_prefix"] == NO_PREFIX)
    sub = df[neg_no_prefix]
    rep.heading(3, "Cantidades negativas en documentos sin prefijo")
    rep.bullets([
        f"Filas: **{fmt_int(len(sub))}**",
        f"Con precio 0: {fmt_int((sub['UnitPrice'] == 0).sum())} · "
        f"con cliente: {fmt_int(sub['has_customer'].sum())}",
    ])
    top = sub["desc"].value_counts(dropna=False).head(15)
    rep.table(["Description", "Filas"],
              [[d, fmt_int(c)] for d, c in top.items()])

    rep.heading(3, "Valores extremos (mayor valor absoluto)")
    idx = q.abs().nlargest(10).index
    rep.table(EXAMPLE_HEADERS, examples(df.loc[idx], slice(None), 10))


def section_price(rep: Report, df: pd.DataFrame) -> None:
    n = len(df)
    p = df["UnitPrice"]
    rep.heading(2, "4. UnitPrice")
    quant = p.quantile([0.01, 0.25, 0.5, 0.75, 0.99])
    rep.bullets([
        f"Mínimo: {fmt_num(p.min())} · máximo: {fmt_num(p.max())}",
        "Percentiles 1/25/50/75/99: " + " · ".join(fmt_num(v) for v in quant),
        f"Precio 0: **{fmt_int((p == 0).sum())}** ({fmt_pct((p == 0).sum(), n)})",
        f"Precio negativo: **{fmt_int((p < 0).sum())}**",
    ])

    if (p < 0).any():
        rep.heading(3, "Precios negativos")
        rep.table(EXAMPLE_HEADERS, examples(df, p < 0, 10))

    rep.heading(3, "Precio 0")
    zero = df[p == 0]
    rep.text(f"Con cliente: {fmt_int(zero['has_customer'].sum())} · "
             f"sin cliente: {fmt_int((~zero['has_customer']).sum())} · "
             f"sin descripción: {fmt_int(zero['desc'].isna().sum())}.")
    top = zero["desc"].value_counts(dropna=False).head(10)
    rep.table(["Description", "Filas"], [[d, fmt_int(c)] for d, c in top.items()])

    rep.heading(3, "Decimales del precio")
    rep.text("Número de decimales con que aparece el precio (usando la representación "
             "más corta del valor leído). Sirve para decidir la precisión de `NUMERIC`.")
    decimals = p.map(lambda x: max(0, -Decimal(repr(float(x))).as_tuple().exponent))
    counts = decimals.value_counts().sort_index()
    rep.table(["Decimales", "Filas"], [[d, fmt_int(c)] for d, c in counts.items()])
    if (decimals > 2).any():
        rep.text("Ejemplos con más de 2 decimales:")
        rep.table(EXAMPLE_HEADERS, examples(df, decimals > 2, 8))


def section_stockcode(rep: Report, df: pd.DataFrame) -> None:
    rep.heading(2, "5. StockCode (producto)")
    raw_types = df["StockCode"].map(lambda v: type(v).__name__).value_counts()
    rep.text("Tipos con que Pandas lee la columna: "
             + ", ".join(f"`{t}` ({fmt_int(c)})" for t, c in raw_types.items()) + ".")
    rep.text(f"Códigos distintos: **{fmt_int(df['stock'].nunique())}**.")

    non_std = ~df["stock"].str.fullmatch(STANDARD_STOCKCODE)
    sub = df[non_std]
    rep.heading(3, "Códigos que no siguen el patrón `5 dígitos + letras opcionales`")
    rep.text(f"Filas: **{fmt_int(len(sub))}** · códigos distintos: "
             f"**{fmt_int(sub['stock'].nunique())}**.")
    rows = []
    for code, g in sorted(sub.groupby("stock"), key=lambda kv: -len(kv[1]))[:40]:
        main_desc = g["desc"].mode(dropna=True)
        rows.append([
            f"`{code}`", main_desc.iloc[0] if len(main_desc) else None,
            fmt_int(len(g)), fmt_int((g["Quantity"] < 0).sum()),
            fmt_int(g["has_customer"].sum()), fmt_num(g["line_amount"].sum()),
        ])
    rep.table(["StockCode", "Descripción más frecuente", "Filas", "Qty < 0",
               "Con cliente", "Σ Qty×Precio"], rows)

    case = df.groupby(df["stock"].str.upper())["stock"].nunique()
    rep.text(f"Códigos que solo se diferencian en mayúsculas/minúsculas: "
             f"**{fmt_int((case > 1).sum())}** grupos.")
    if (case > 1).any():
        sample = case[case > 1].index[:10]
        groups = [", ".join(f"`{c}`" for c in sorted(df.loc[df["stock"].str.upper() == u, "stock"].unique()))
                  for u in sample]
        rep.bullets(groups)

    n_desc = df.groupby("stock")["desc"].nunique()
    rep.heading(3, "Códigos con varias descripciones")
    rep.text(f"Códigos con más de una descripción distinta: **{fmt_int((n_desc > 1).sum())}** "
             f"de {fmt_int(len(n_desc))}.")
    rows = []
    for code in n_desc.sort_values(ascending=False).head(5).index:
        descs = df.loc[df["stock"] == code, "desc"].dropna().unique()
        rows.append([f"`{code}`", len(descs), " / ".join(descs[:5])])
    rep.table(["StockCode", "Nº descripciones", "Algunas descripciones"], rows)


def section_description(rep: Report, df: pd.DataFrame) -> None:
    rep.heading(2, "6. Description")
    d = df["desc"]
    nulls = d.isna()
    numeric = df["Description"].map(lambda v: isinstance(v, (int, float)) and not pd.isna(v))
    rep.bullets([
        f"Guardadas por Excel como número: {fmt_int(numeric.sum())}"
        + (f" ({', '.join(f'`{v}`' for v in df.loc[numeric, 'Description'].unique()[:5])})"
           if numeric.any() else ""),
        f"Nulas: **{fmt_int(nulls.sum())}** · de ellas con precio 0: "
        f"{fmt_int((nulls & (df['UnitPrice'] == 0)).sum())} · con cliente: "
        f"{fmt_int((nulls & df['has_customer']).sum())}",
        f"Con espacios al inicio o al final: {fmt_int((d.dropna() != d.dropna().str.strip()).sum())}",
    ])
    lower = d.notna() & d.str.contains("[a-z]", na=False) & (d == d.str.lower())
    rep.heading(3, "Descripciones solo en minúsculas")
    rep.text("El catálogo está en mayúsculas; las descripciones en minúsculas suelen ser "
             f"anotaciones manuales. Filas: **{fmt_int(lower.sum())}**.")
    top = df[lower].groupby("desc").agg(filas=("desc", "size"), qty=("Quantity", "sum"))
    top = top.sort_values("filas", ascending=False).head(20)
    rep.table(["Description", "Filas", "Σ Quantity"],
              [[i, fmt_int(r.filas), fmt_int(r.qty)] for i, r in top.iterrows()])


def section_customer(rep: Report, df: pd.DataFrame) -> None:
    n = len(df)
    c = df["CustomerID"]
    rep.heading(2, "7. CustomerID")
    non_null = c.dropna()
    integral = bool((non_null % 1 == 0).all())
    rep.bullets([
        f"Nulos: **{fmt_int(c.isna().sum())}** ({fmt_pct(c.isna().sum(), n)})",
        f"Clientes distintos: **{fmt_int(non_null.nunique())}**",
        f"dtype leído: `{c.dtype}` · ¿todos los valores son enteros?: {'sí' if integral else 'no'}",
        f"Rango: {fmt_int(non_null.min())} – {fmt_int(non_null.max())}",
    ])

    per_invoice = df.groupby("invoice")["has_customer"].agg(["all", "any"])
    rep.text("Documentos según tengan cliente:")
    rep.table(["Situación", "Documentos"], [
        ["Todas las líneas con cliente", fmt_int(per_invoice["all"].sum())],
        ["Ninguna línea con cliente", fmt_int((~per_invoice["any"]).sum())],
        ["Mezcla", fmt_int((per_invoice["any"] & ~per_invoice["all"]).sum())],
    ])

    countries = df[df["has_customer"]].groupby("CustomerID")["Country"].nunique()
    rep.text(f"Clientes asociados a más de un país: **{fmt_int((countries > 1).sum())}**.")


def section_consistency(rep: Report, df: pd.DataFrame) -> None:
    rep.heading(2, "8. Coherencia dentro de cada documento")
    rep.text("Un mismo documento debería tener una sola fecha, un solo país y un solo cliente.")
    tmp = df.assign(cust=df["CustomerID"].fillna(-1))
    per = tmp.groupby("invoice").agg(
        fechas=("InvoiceDate", "nunique"),
        paises=("Country", "nunique"),
        clientes=("cust", "nunique"),
    )
    rep.table(["Comprobación", "Documentos que la incumplen"], [
        ["Más de una fecha/hora", fmt_int((per["fechas"] > 1).sum())],
        ["Más de un país", fmt_int((per["paises"] > 1).sum())],
        ["Más de un cliente (vacío cuenta como valor)", fmt_int((per["clientes"] > 1).sum())],
    ])
    multi_date = per.index[per["fechas"] > 1][:8]
    if len(multi_date):
        rows = []
        for inv in multi_date:
            dates = df.loc[df["invoice"] == inv, "InvoiceDate"]
            rows.append([inv, dates.min(), dates.max(), fmt_int(dates.nunique())])
        rep.text("Ejemplos de documentos con varias fechas:")
        rep.table(["InvoiceNo", "Primera", "Última", "Fechas distintas"], rows)


def section_dates(rep: Report, df: pd.DataFrame) -> None:
    rep.heading(2, "9. InvoiceDate")
    d = df["InvoiceDate"]
    days_with_data = d.dt.normalize().nunique()
    calendar_days = (d.max().normalize() - d.min().normalize()).days + 1
    rep.bullets([
        f"Desde **{d.min()}** hasta **{d.max()}**",
        f"Días con datos: {fmt_int(days_with_data)} de {fmt_int(calendar_days)} días naturales",
        f"Filas con segundos distintos de 0: {fmt_int((d.dt.second != 0).sum())}",
        f"Hora mínima: {d.dt.hour.min()}:00 · hora máxima: {d.dt.hour.max()}:00",
        "Zona horaria: " + ("no indicada (fechas *naive*)" if d.dt.tz is None else str(d.dt.tz)),
    ])

    rep.heading(3, "Filas y documentos por mes")
    month = d.dt.to_period("M")
    g = df.groupby(month).agg(filas=("invoice", "size"), docs=("invoice", "nunique"))
    rep.table(["Mes", "Filas", "Documentos"],
              [[str(m), fmt_int(r.filas), fmt_int(r.docs)] for m, r in g.iterrows()])

    rep.heading(3, "Filas por día de la semana")
    wd = d.dt.day_of_week.value_counts().reindex(range(7), fill_value=0)
    rep.table(["Día", "Filas"], [[WEEKDAYS_ES[i], fmt_int(c)] for i, c in wd.items()])


def section_duplicates(rep: Report, raw: pd.DataFrame, df: pd.DataFrame) -> None:
    rep.heading(2, "10. Duplicados y claves candidatas")
    dup_extra = raw.duplicated(keep="first")
    dup_all = raw.duplicated(keep=False)
    groups = raw[dup_all].groupby(list(raw.columns), dropna=False).size()
    rep.bullets([
        f"Filas idénticas en las 8 columnas (copias sobrantes): **{fmt_int(dup_extra.sum())}**",
        f"Grupos de filas idénticas: {fmt_int(len(groups))} · tamaño máximo de grupo: "
        f"{fmt_int(groups.max()) if len(groups) else 0}",
        "Copias sobrantes por prefijo: " + ", ".join(
            f"{p}: {fmt_int(c)}" for p, c in df[dup_extra].groupby("invoice_prefix").size().items()),
    ])
    rep.text("Que dos filas sean idénticas no prueba que sean un error: pueden ser dos "
             "líneas legítimas iguales dentro del mismo pedido (ver sección 6.7 del documento "
             "de producto). El archivo no tiene identificador de línea.")

    rep.heading(3, "¿Qué combinación de columnas identifica una línea?")
    keys = [
        ["InvoiceNo", "StockCode"],
        ["InvoiceNo", "StockCode", "Quantity"],
        ["InvoiceNo", "StockCode", "Quantity", "UnitPrice"],
        ["InvoiceNo", "StockCode", "Description", "Quantity", "UnitPrice"],
    ]
    rows = []
    for key in keys:
        repeated = raw.duplicated(subset=key, keep=False).sum()
        rows.append([" + ".join(key), fmt_int(repeated), fmt_pct(repeated, len(raw))])
    rep.table(["Clave", "Filas que no son únicas", "%"], rows)


def section_country(rep: Report, df: pd.DataFrame) -> None:
    rep.heading(2, "11. Country")
    g = df.groupby("Country").agg(
        filas=("invoice", "size"),
        docs=("invoice", "nunique"),
        clientes=("CustomerID", "nunique"),
    ).sort_values("filas", ascending=False)
    rep.text(f"Valores distintos: **{fmt_int(len(g))}**.")
    rep.table(["Country", "Filas", "Documentos", "Clientes"],
              [[c, fmt_int(r.filas), fmt_int(r.docs), fmt_int(r.clientes)] for c, r in g.iterrows()])


def section_amounts(rep: Report, df: pd.DataFrame) -> None:
    rep.heading(2, "12. Importe de línea calculado (Quantity × UnitPrice)")
    rep.text("Cálculo exploratorio con `float`. La moneda no aparece en el archivo.")
    a = df["line_amount"]
    rows = []
    for prefix, g in df.groupby("invoice_prefix"):
        la = g["line_amount"]
        rows.append([prefix, fmt_num(la[la > 0].sum()), fmt_num(la[la < 0].sum()), fmt_num(la.sum())])
    rows.append(["**Total**", fmt_num(a[a > 0].sum()), fmt_num(a[a < 0].sum()), fmt_num(a.sum())])
    rep.table(["Prefijo", "Σ positivos", "Σ negativos", "Σ neto"], rows)

    non_std = ~df["stock"].str.fullmatch(STANDARD_STOCKCODE)
    rep.text(f"Importe neto de líneas con código no estándar: **{fmt_num(a[non_std].sum())}** "
             f"({fmt_int(non_std.sum())} filas).")


def section_cancellations(rep: Report, df: pd.DataFrame) -> None:
    rep.heading(2, "13. ¿Las cancelaciones tienen una venta previa?")
    rep.text("Heurística: una línea de un documento `C` con cliente se considera emparejada si "
             "existe una venta (sin prefijo, Qty > 0) del mismo cliente y el mismo StockCode "
             "con fecha igual o anterior.")
    canc = df[(df["invoice_prefix"] == "C") & df["has_customer"]][["CustomerID", "stock", "InvoiceDate"]]
    canc = canc.reset_index()
    sales = df[(df["invoice_prefix"] == NO_PREFIX) & (df["Quantity"] > 0) & df["has_customer"]]
    sales = sales[["CustomerID", "stock", "InvoiceDate"]].rename(columns={"InvoiceDate": "sale_date"})
    merged = canc.merge(sales, on=["CustomerID", "stock"])
    merged = merged[merged["sale_date"] <= merged["InvoiceDate"]]
    matched = canc["index"].isin(merged["index"])
    rep.table(["Situación", "Líneas de cancelación"], [
        ["Con venta previa encontrada", fmt_int(matched.sum())],
        ["Sin venta previa en el archivo", fmt_int((~matched).sum())],
        ["Cancelaciones sin cliente (no evaluables)",
         fmt_int(((df["invoice_prefix"] == "C") & ~df["has_customer"]).sum())],
    ])
    rep.text("Las cancelaciones sin venta previa pueden referirse a ventas anteriores al "
             "inicio del archivo; restarlas haría negativo el periodo en que aparecen.")


# --------------------------------------------------------------------------
# Programa
# --------------------------------------------------------------------------

def build_report(path: Path) -> tuple[str, pd.DataFrame]:
    started = time.perf_counter()
    raw, sheets = load(path)
    load_seconds = time.perf_counter() - started
    df = add_helper_columns(raw)

    rep = Report()
    rep.heading(1, "Inspección de Online Retail")
    rep.text("> Informe generado automáticamente por `backend/scripts/inspect_online_retail.py`. "
             "No editar a mano: volver a ejecutar el script.")
    rep.bullets([
        f"Archivo: `{path.name}` ({fmt_num(path.stat().st_size / 1_048_576, 1)} MiB)",
        f"SHA-256: `{sha256_of(path)}`",
        f"Hojas: {', '.join(f'`{s}`' for s in sheets)} (se analiza la primera)",
        f"Filas: **{fmt_int(len(raw))}** · columnas: **{len(raw.columns)}**",
        f"Generado: {datetime.now():%Y-%m-%d %H:%M} · lectura del Excel: {fmt_num(load_seconds, 1)} s",
    ])

    section_columns(rep, raw)
    section_invoice(rep, df)
    section_quantity(rep, df)
    section_price(rep, df)
    section_stockcode(rep, df)
    section_description(rep, df)
    section_customer(rep, df)
    section_consistency(rep, df)
    section_dates(rep, df)
    section_duplicates(rep, raw, df)
    section_country(rep, df)
    section_amounts(rep, df)
    section_cancellations(rep, df)
    return rep.render(), df


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    if not args.input.exists():
        raise SystemExit(f"No se encuentra el archivo: {args.input}")

    print(f"Leyendo {args.input} …")
    markdown, df = build_report(args.input)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(markdown, encoding="utf-8")
    print(f"Filas analizadas: {fmt_int(len(df))}")
    print(f"Informe escrito en {args.output}")


if __name__ == "__main__":
    main()
