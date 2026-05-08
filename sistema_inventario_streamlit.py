import io
from datetime import datetime

import pandas as pd
import streamlit as st

try:
    import gspread
    from google.oauth2.service_account import Credentials
except ImportError:
    gspread = None
    Credentials = None

# =========================================================
# CONFIGURACIÓN GENERAL
# =========================================================
NOMBRE_HOJA_GOOGLE = "Inventario Materiales"
NOMBRE_PESTANA = "Inventario"

ENCABEZADOS = [
    "ID",
    "Número Serie",
    "SAP",
    "SOLOT",
    "Documento Material",
    "Nombre Usuario",
    "Almacén",
    "Sociedad",
    "Centro",
    "Material",
    "Orden Compra",
    "Stock",
    "Stock Original",
    "Última Actualización",
]

st.set_page_config(
    page_title="Sistema de Inventario",
    page_icon="📦",
    layout="wide",
)

# =========================================================
# CONEXIÓN GOOGLE SHEETS
# =========================================================

def conectar_google_sheets():
    """Conecta con Google Sheets usando st.secrets.

    En Streamlit Cloud debes crear el secret [gcp_service_account]
    con el contenido del JSON de la cuenta de servicio.
    """
    if gspread is None or Credentials is None:
        st.error("Faltan librerías. Instala: pip install gspread google-auth pandas openpyxl streamlit")
        st.stop()

    try:
        scopes = [
            "https://www.googleapis.com/auth/spreadsheets",
            "https://www.googleapis.com/auth/drive",
        ]

        if "gcp_service_account" not in st.secrets:
            st.error(
                "No encontré las credenciales en Streamlit Secrets. "
                "Debes agregar el JSON de Google Cloud como [gcp_service_account]."
            )
            st.stop()

        credentials = Credentials.from_service_account_info(
            st.secrets["gcp_service_account"],
            scopes=scopes,
        )
        client = gspread.authorize(credentials)
        spreadsheet = client.open(NOMBRE_HOJA_GOOGLE)

        try:
            worksheet = spreadsheet.worksheet(NOMBRE_PESTANA)
        except gspread.WorksheetNotFound:
            worksheet = spreadsheet.add_worksheet(title=NOMBRE_PESTANA, rows=1000, cols=len(ENCABEZADOS))

        primera_fila = worksheet.row_values(1)
        if primera_fila != ENCABEZADOS:
            worksheet.clear()
            worksheet.append_row(ENCABEZADOS)

        return worksheet

    except Exception as error:
        st.error(f"No se pudo conectar con Google Sheets: {error}")
        st.stop()


@st.cache_data(ttl=5)
def cargar_datos_cache():
    worksheet = conectar_google_sheets()
    registros = worksheet.get_all_records()
    df = pd.DataFrame(registros)

    if df.empty:
        df = pd.DataFrame(columns=ENCABEZADOS)

    for columna in ENCABEZADOS:
        if columna not in df.columns:
            df[columna] = ""

    df = df[ENCABEZADOS]

    for col in ["ID", "Stock", "Stock Original"]:
        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0).astype(int)

    return df


def guardar_datos(df):
    worksheet = conectar_google_sheets()
    df_guardar = df.copy()
    df_guardar = df_guardar[ENCABEZADOS]
    df_guardar = df_guardar.fillna("")

    worksheet.clear()
    worksheet.update([ENCABEZADOS] + df_guardar.values.tolist())
    st.cache_data.clear()


def cargar_datos():
    return cargar_datos_cache().copy()


def proximo_id(df):
    if df.empty or df["ID"].max() == 0:
        return 1
    return int(df["ID"].max()) + 1


def ahora():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

# =========================================================
# INTERFAZ
# =========================================================

st.title("📦 Sistema de Inventario de Materiales")
st.caption("Versión online en Streamlit conectada a Google Sheets")

with st.sidebar:
    st.header("Menú")
    seccion = st.radio(
        "Selecciona una opción",
        [
            "Ver inventario",
            "Agregar material",
            "Rebajar stock",
            "Buscar por SAP",
            "Modificar / eliminar",
            "Importar / exportar",
        ],
    )

    if st.button("🔄 Actualizar datos"):
        st.cache_data.clear()
        st.rerun()

# Cargar base
inventario = cargar_datos()

# KPIs superiores
stock_total = int(inventario["Stock"].sum()) if not inventario.empty else 0
stock_original = int(inventario["Stock Original"].sum()) if not inventario.empty else 0
stock_rebajado = stock_original - stock_total
materiales = len(inventario)

col1, col2, col3, col4 = st.columns(4)
col1.metric("Materiales", materiales)
col2.metric("Stock original", stock_original)
col3.metric("Stock rebajado", stock_rebajado)
col4.metric("Stock disponible", stock_total)

st.divider()

# =========================================================
# VER INVENTARIO
# =========================================================
if seccion == "Ver inventario":
    st.subheader("Inventario completo")

    filtro_sap = st.text_input("Filtrar por SAP")
    filtro_material = st.text_input("Filtrar por nombre de material")

    df_mostrar = inventario.copy()
    if filtro_sap:
        df_mostrar = df_mostrar[df_mostrar["SAP"].astype(str).str.contains(filtro_sap, case=False, na=False)]
    if filtro_material:
        df_mostrar = df_mostrar[df_mostrar["Material"].astype(str).str.contains(filtro_material, case=False, na=False)]

    st.dataframe(df_mostrar, use_container_width=True, hide_index=True)

# =========================================================
# AGREGAR MATERIAL
# =========================================================
elif seccion == "Agregar material":
    st.subheader("Agregar nuevo material")

    with st.form("form_agregar"):
        c1, c2, c3 = st.columns(3)
        serie = c1.text_input("Número Serie")
        sap = c2.text_input("SAP")
        solot = c3.text_input("SOLOT")

        c4, c5, c6 = st.columns(3)
        documento = c4.text_input("Documento Material")
        usuario = c5.text_input("Nombre Usuario")
        almacen = c6.text_input("Almacén")

        c7, c8, c9 = st.columns(3)
        sociedad = c7.text_input("Sociedad")
        centro = c8.text_input("Centro")
        material = c9.text_input("Nombre Material")

        c10, c11 = st.columns(2)
        orden = c10.text_input("Orden Compra")
        cantidad = c11.number_input("Cantidad", min_value=0, step=1)

        enviar = st.form_submit_button("Agregar material")

    if enviar:
        campos = [serie, sap, solot, documento, usuario, almacen, sociedad, centro, material, orden]
        if not all(str(campo).strip() for campo in campos) or cantidad <= 0:
            st.warning("Completa todos los campos y agrega una cantidad mayor a 0.")
        else:
            nuevo = {
                "ID": proximo_id(inventario),
                "Número Serie": serie.strip(),
                "SAP": sap.strip(),
                "SOLOT": solot.strip(),
                "Documento Material": documento.strip(),
                "Nombre Usuario": usuario.strip(),
                "Almacén": almacen.strip(),
                "Sociedad": sociedad.strip(),
                "Centro": centro.strip(),
                "Material": material.strip(),
                "Orden Compra": orden.strip(),
                "Stock": int(cantidad),
                "Stock Original": int(cantidad),
                "Última Actualización": ahora(),
            }
            inventario = pd.concat([inventario, pd.DataFrame([nuevo])], ignore_index=True)
            guardar_datos(inventario)
            st.success("Material agregado correctamente.")
            st.rerun()

# =========================================================
# REBAJAR STOCK
# =========================================================
elif seccion == "Rebajar stock":
    st.subheader("Rebajar stock")

    modo = st.radio("Tipo de rebaja", ["Por número de serie", "Por SAP"], horizontal=True)

    if modo == "Por número de serie":
        with st.form("form_rebaja_serie"):
            serie = st.text_input("Número Serie")
            cantidad_rebaja = st.number_input("Cantidad a rebajar", min_value=1, step=1)
            rebajar = st.form_submit_button("Rebajar por serie")

        if rebajar:
            mask = inventario["Número Serie"].astype(str).str.lower() == serie.strip().lower()
            encontrados = inventario[mask]

            if encontrados.empty:
                st.error("Material no encontrado.")
            else:
                idx = encontrados.index[0]
                stock_actual = int(inventario.loc[idx, "Stock"])

                if cantidad_rebaja > stock_actual:
                    st.warning(f"No hay suficiente stock. Disponible actual: {stock_actual}")
                else:
                    inventario.loc[idx, "Stock"] = stock_actual - int(cantidad_rebaja)
                    inventario.loc[idx, "Última Actualización"] = ahora()
                    guardar_datos(inventario)
                    st.success(f"Rebaja realizada. Disponible actual: {stock_actual - int(cantidad_rebaja)}")
                    st.rerun()

    else:
        with st.form("form_rebaja_sap"):
            sap = st.text_input("SAP")
            cantidad_rebaja = st.number_input("Cantidad a rebajar por SAP", min_value=1, step=1)
            rebajar = st.form_submit_button("Rebajar por SAP")

        if rebajar:
            mask = inventario["SAP"].astype(str).str.lower() == sap.strip().lower()
            disponibles = inventario[mask & (inventario["Stock"] > 0)].copy()
            stock_total_sap = int(disponibles["Stock"].sum()) if not disponibles.empty else 0

            if disponibles.empty:
                st.error("No se encontró stock disponible para ese SAP.")
            elif cantidad_rebaja > stock_total_sap:
                st.warning(f"No hay suficiente stock para ese SAP. Disponible actual: {stock_total_sap}")
            else:
                pendiente = int(cantidad_rebaja)
                for idx in disponibles.index:
                    if pendiente == 0:
                        break
                    stock_actual = int(inventario.loc[idx, "Stock"])
                    rebaja_item = min(stock_actual, pendiente)
                    inventario.loc[idx, "Stock"] = stock_actual - rebaja_item
                    inventario.loc[idx, "Última Actualización"] = ahora()
                    pendiente -= rebaja_item

                guardar_datos(inventario)
                nuevo_disponible = int(inventario[mask]["Stock"].sum())
                total_original = int(inventario[mask]["Stock Original"].sum())
                total_rebajado = total_original - nuevo_disponible

                st.success(
                    f"SAP {sap.upper()} rebajado correctamente. "
                    f"Total rebajado/consumido: {total_rebajado}. Disponible actual: {nuevo_disponible}."
                )
                st.rerun()

# =========================================================
# BUSCAR POR SAP
# =========================================================
elif seccion == "Buscar por SAP":
    st.subheader("Buscar información por SAP")
    sap_busqueda = st.text_input("Ingrese SAP")

    if st.button("Buscar"):
        if not sap_busqueda.strip():
            st.warning("Ingrese un SAP para buscar.")
        else:
            resultado = inventario[inventario["SAP"].astype(str).str.lower() == sap_busqueda.strip().lower()].copy()

            if resultado.empty:
                st.error("No se encontraron materiales con ese SAP.")
            else:
                total_original = int(resultado["Stock Original"].sum())
                total_disponible = int(resultado["Stock"].sum())
                total_rebajado = total_original - total_disponible

                c1, c2, c3 = st.columns(3)
                c1.metric("Cantidad total", total_original)
                c2.metric("Cantidad rebajada / consumida", total_rebajado)
                c3.metric("Cantidad disponible", total_disponible)

                st.dataframe(resultado, use_container_width=True, hide_index=True)

# =========================================================
# MODIFICAR / ELIMINAR
# =========================================================
elif seccion == "Modificar / eliminar":
    st.subheader("Modificar o eliminar material")

    if inventario.empty:
        st.info("No hay materiales cargados.")
    else:
        ids = inventario["ID"].astype(int).tolist()
        id_sel = st.selectbox("Seleccione ID del material", ids)
        fila = inventario[inventario["ID"] == id_sel].iloc[0]

        with st.form("form_modificar"):
            c1, c2, c3 = st.columns(3)
            serie = c1.text_input("Número Serie", value=str(fila["Número Serie"]))
            sap = c2.text_input("SAP", value=str(fila["SAP"]))
            solot = c3.text_input("SOLOT", value=str(fila["SOLOT"]))

            c4, c5, c6 = st.columns(3)
            documento = c4.text_input("Documento Material", value=str(fila["Documento Material"]))
            usuario = c5.text_input("Nombre Usuario", value=str(fila["Nombre Usuario"]))
            almacen = c6.text_input("Almacén", value=str(fila["Almacén"]))

            c7, c8, c9 = st.columns(3)
            sociedad = c7.text_input("Sociedad", value=str(fila["Sociedad"]))
            centro = c8.text_input("Centro", value=str(fila["Centro"]))
            material = c9.text_input("Nombre Material", value=str(fila["Material"]))

            c10, c11, c12 = st.columns(3)
            orden = c10.text_input("Orden Compra", value=str(fila["Orden Compra"]))
            stock = c11.number_input("Stock", min_value=0, step=1, value=int(fila["Stock"]))
            stock_original = c12.number_input("Stock Original", min_value=0, step=1, value=int(fila["Stock Original"]))

            guardar = st.form_submit_button("Guardar modificación")

        if guardar:
            idx = inventario[inventario["ID"] == id_sel].index[0]
            inventario.loc[idx, ENCABEZADOS] = [
                id_sel,
                serie.strip(),
                sap.strip(),
                solot.strip(),
                documento.strip(),
                usuario.strip(),
                almacen.strip(),
                sociedad.strip(),
                centro.strip(),
                material.strip(),
                orden.strip(),
                int(stock),
                int(max(stock_original, stock)),
                ahora(),
            ]
            guardar_datos(inventario)
            st.success("Material modificado correctamente.")
            st.rerun()

        st.warning("Eliminar es permanente.")
        confirmar = st.checkbox("Confirmo que deseo eliminar este material")
        if st.button("Eliminar material", disabled=not confirmar):
            inventario = inventario[inventario["ID"] != id_sel].copy()
            guardar_datos(inventario)
            st.success("Material eliminado correctamente.")
            st.rerun()

# =========================================================
# IMPORTAR / EXPORTAR
# =========================================================
elif seccion == "Importar / exportar":
    st.subheader("Importar / exportar base de datos")

    st.write("Exportar inventario actual:")
    csv_data = inventario.to_csv(index=False, sep=";").encode("utf-8-sig")
    st.download_button(
        "Descargar CSV",
        data=csv_data,
        file_name="base_datos_inventario.csv",
        mime="text/csv",
    )

    excel_buffer = io.BytesIO()
    with pd.ExcelWriter(excel_buffer, engine="openpyxl") as writer:
        inventario.to_excel(writer, index=False, sheet_name="Inventario")
    st.download_button(
        "Descargar Excel",
        data=excel_buffer.getvalue(),
        file_name="base_datos_inventario.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )

    st.divider()
    st.write("Importar CSV con los mismos encabezados del sistema:")
    archivo = st.file_uploader("Subir CSV", type=["csv"])

    if archivo is not None:
        try:
            nuevo_df = pd.read_csv(archivo, sep=";")
            for columna in ENCABEZADOS:
                if columna not in nuevo_df.columns:
                    nuevo_df[columna] = ""
            nuevo_df = nuevo_df[ENCABEZADOS]
            for col in ["ID", "Stock", "Stock Original"]:
                nuevo_df[col] = pd.to_numeric(nuevo_df[col], errors="coerce").fillna(0).astype(int)

            st.dataframe(nuevo_df, use_container_width=True, hide_index=True)

            reemplazar = st.checkbox("Reemplazar toda la base actual con este CSV")
            if st.button("Importar CSV", disabled=not reemplazar):
                guardar_datos(nuevo_df)
                st.success("CSV importado correctamente.")
                st.rerun()
        except Exception as error:
            st.error(f"No se pudo leer el CSV: {error}")
