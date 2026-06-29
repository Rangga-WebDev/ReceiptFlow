"""ReceiptFlow — aplikasi Streamlit untuk mengubah foto struk menjadi spreadsheet.

Jalankan dengan::

    streamlit run app.py
"""

from __future__ import annotations

import sys
from datetime import date, datetime
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

# --- Pastikan paket di src/ bisa di-import ---
SRC_DIR = Path(__file__).resolve().parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from receiptflow import __version__  # noqa: E402
from receiptflow.config import config  # noqa: E402
from receiptflow.core.analytics import ExpenseAnalytics  # noqa: E402
from receiptflow.core.categorizer import ALL_CATEGORIES  # noqa: E402
from receiptflow.schemas import ReceiptData, ReceiptItem  # noqa: E402
from receiptflow.services.receipt_service import ReceiptService  # noqa: E402
from receiptflow.storage.google_sheet_storage import GoogleSheetError  # noqa: E402
from receiptflow.utils.file_utils import save_uploaded_file  # noqa: E402
from receiptflow.utils.money_utils import format_rupiah  # noqa: E402

# --------------------------------------------------------------------------- #
# Konfigurasi halaman
# --------------------------------------------------------------------------- #
st.set_page_config(
    page_title="ReceiptFlow",
    page_icon="🧾",
    layout="wide",
    initial_sidebar_state="expanded",
)

CARD_CSS = """
<style>
    .block-container { padding-top: 2rem; }
    div[data-testid="stMetric"] {
        background: #f7f9fc;
        border: 1px solid #e6e9ef;
        border-radius: 12px;
        padding: 16px 18px;
    }
    div[data-testid="stMetricLabel"] { opacity: 0.7; }
</style>
"""
st.markdown(CARD_CSS, unsafe_allow_html=True)


@st.cache_resource(show_spinner=False)
def get_service() -> ReceiptService:
    """Service di-cache agar tidak dibuat ulang setiap rerun."""
    config.ensure_directories()
    return ReceiptService()


# --------------------------------------------------------------------------- #
# Helper
# --------------------------------------------------------------------------- #
def _to_date(value: str | None) -> date:
    if not value:
        return date.today()
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except (ValueError, TypeError):
        return date.today()


def items_to_dataframe(items: list[ReceiptItem]) -> pd.DataFrame:
    if not items:
        return pd.DataFrame(
            [{"item_name": "", "quantity": 1, "category": "Lainnya", "price": 0}]
        )
    return pd.DataFrame(
        [
            {
                "item_name": item.item_name,
                "quantity": item.quantity,
                "category": item.category,
                "price": item.price,
            }
            for item in items
        ]
    )


def build_receipt(edited_df: pd.DataFrame, meta: dict) -> ReceiptData:
    items: list[ReceiptItem] = []
    for _, row in edited_df.iterrows():
        name = str(row.get("item_name", "") or "").strip()
        if not name:
            continue
        items.append(
            ReceiptItem(
                item_name=name,
                quantity=float(row.get("quantity") or 0),
                category=str(row.get("category") or "Lainnya"),
                price=int(row.get("price") or 0),
            )
        )
    return ReceiptData(
        store_name=meta["store_name"],
        transaction_date=meta["transaction_date"],
        items=items,
        subtotal=int(meta["subtotal"]),
        tax=int(meta["tax"]),
        discount=int(meta["discount"]),
        total=int(meta["total"]),
        raw_text=meta.get("raw_text", ""),
    )


ITEM_COLUMN_CONFIG = {
    "item_name": st.column_config.TextColumn("Nama Item", width="large", required=False),
    "quantity": st.column_config.NumberColumn("Qty", min_value=0.0, step=1.0, format="%.0f"),
    "category": st.column_config.SelectboxColumn("Kategori", options=ALL_CATEGORIES),
    "price": st.column_config.NumberColumn("Harga (Rp)", min_value=0, step=500, format="%d"),
}


# --------------------------------------------------------------------------- #
# Halaman: Scan & Proses
# --------------------------------------------------------------------------- #
def page_scan(service: ReceiptService) -> None:
    st.header("🧾 Scan & Proses Struk")
    st.caption("Upload foto struk, jalankan OCR, lalu periksa & simpan hasilnya.")

    uploaded = st.file_uploader(
        "Upload foto struk (jpg, jpeg, png)",
        type=["jpg", "jpeg", "png"],
        accept_multiple_files=False,
    )

    col_preview, col_action = st.columns([1, 1])
    if uploaded is not None:
        with col_preview:
            st.image(uploaded, caption="Preview struk", use_container_width=True)
        with col_action:
            st.write("")
            if st.button("🔍 Proses OCR", type="primary", use_container_width=True):
                with st.spinner("Memperbaiki gambar & membaca teks (OCR)..."):
                    try:
                        image_path = save_uploaded_file(uploaded, config.raw_dir)
                        result = service.process_receipt(image_path)
                    except Exception as exc:  # tampilkan error secara ramah ke user
                        st.error(f"Gagal memproses struk: {exc}")
                        return
                receipt = result.receipt
                st.session_state["result_ready"] = True
                st.session_state["raw_text"] = result.raw_text
                st.session_state["items_df"] = items_to_dataframe(receipt.items)
                st.session_state["meta_defaults"] = {
                    "store_name": receipt.store_name,
                    "transaction_date": receipt.transaction_date,
                    "subtotal": receipt.subtotal,
                    "tax": receipt.tax,
                    "discount": receipt.discount,
                    "total": receipt.total,
                }
                st.session_state["validation_messages"] = (
                    result.validation.warnings + result.validation.errors
                )
                st.success("OCR selesai! Periksa & edit hasil di bawah ini.")

    if not st.session_state.get("result_ready"):
        st.info("Belum ada hasil. Upload struk lalu klik **Proses OCR**.")
        return

    _render_result_editor(service)


def _render_result_editor(service: ReceiptService) -> None:
    defaults = st.session_state["meta_defaults"]

    # --- Raw OCR ---
    with st.expander("📄 Lihat hasil OCR mentah"):
        st.text(st.session_state.get("raw_text", "") or "(kosong)")

    # --- Warning validasi ---
    messages = st.session_state.get("validation_messages", [])
    if messages:
        with st.expander(f"⚠️ Catatan validasi ({len(messages)})", expanded=True):
            for msg in messages:
                st.warning(msg)

    # --- Informasi struk ---
    st.subheader("Informasi Struk")
    c1, c2, c3 = st.columns(3)
    store_name = c1.text_input("Nama Toko", value=defaults["store_name"])
    transaction_date = c2.date_input(
        "Tanggal Transaksi", value=_to_date(defaults["transaction_date"])
    )
    total = c3.number_input("Total Belanja (Rp)", value=int(defaults["total"]), step=500)

    # --- Tabel item (editable) ---
    st.subheader("Item Belanja (bisa diedit)")
    edited_df = st.data_editor(
        st.session_state["items_df"],
        column_config=ITEM_COLUMN_CONFIG,
        num_rows="dynamic",
        use_container_width=True,
        key="items_editor",
    )

    items_total = int(pd.to_numeric(edited_df["price"], errors="coerce").fillna(0).sum())
    st.caption(f"Jumlah harga item saat ini: **{format_rupiah(items_total)}**")

    # --- Subtotal / pajak / diskon ---
    s1, s2, s3 = st.columns(3)
    subtotal = s1.number_input("Subtotal (Rp)", value=int(defaults["subtotal"]), step=500)
    tax = s2.number_input("Pajak / PPN (Rp)", value=int(defaults["tax"]), step=500)
    discount = s3.number_input("Diskon (Rp)", value=int(defaults["discount"]), step=500)

    meta = {
        "store_name": store_name,
        "transaction_date": transaction_date.strftime("%Y-%m-%d"),
        "subtotal": subtotal,
        "tax": tax,
        "discount": discount,
        "total": total,
        "raw_text": st.session_state.get("raw_text", ""),
    }

    # --- Tombol simpan ---
    st.subheader("Simpan Data")
    b1, b2, b3 = st.columns(3)

    if b1.button("💾 Simpan ke CSV", use_container_width=True):
        receipt = build_receipt(edited_df, meta)
        rows = service.save_to_csv(receipt)
        st.success(f"Tersimpan {rows} baris ke CSV.")

    if b2.button("🗄️ Simpan ke SQLite", use_container_width=True):
        receipt = build_receipt(edited_df, meta)
        receipt_id = service.save_to_sqlite(receipt)
        st.success(f"Tersimpan ke SQLite (receipt #{receipt_id}).")

    gs_configured = service.is_google_sheet_configured()
    if b3.button(
        "📊 Sync ke Google Sheet",
        use_container_width=True,
        disabled=not gs_configured,
        help=None if gs_configured else "Kredensial Google belum diatur (lihat README).",
    ):
        receipt = build_receipt(edited_df, meta)
        try:
            rows = service.sync_to_google_sheet(receipt)
            st.success(f"Tersinkron {rows} baris ke Google Sheet.")
        except GoogleSheetError as exc:
            st.error(f"Gagal sync Google Sheet: {exc}")


# --------------------------------------------------------------------------- #
# Halaman: Riwayat Transaksi
# --------------------------------------------------------------------------- #
def page_history(service: ReceiptService) -> None:
    st.header("📚 Riwayat Transaksi")
    source = st.radio("Sumber data", ["CSV", "SQLite"], horizontal=True)
    df = service.load_receipts("sqlite" if source == "SQLite" else "csv")

    if df.empty:
        st.info("Belum ada data tersimpan. Proses & simpan struk terlebih dahulu.")
        return

    st.caption(f"Total **{len(df)}** baris item tercatat.")
    st.dataframe(df, use_container_width=True, hide_index=True)

    st.download_button(
        "⬇️ Download CSV",
        data=df.to_csv(index=False).encode("utf-8"),
        file_name="receiptflow_export.csv",
        mime="text/csv",
    )


# --------------------------------------------------------------------------- #
# Halaman: Dashboard Analytics
# --------------------------------------------------------------------------- #
def page_dashboard(service: ReceiptService) -> None:
    st.header("📈 Dashboard Pengeluaran")

    source = st.radio("Sumber data", ["CSV", "SQLite"], horizontal=True, key="dash_source")
    df = service.load_receipts("sqlite" if source == "SQLite" else "csv")
    analytics = ExpenseAnalytics(df)

    if analytics.is_empty:
        st.info("Belum ada data untuk dianalisis. Proses & simpan struk terlebih dahulu.")
        return

    # --- Filter ---
    f1, f2 = st.columns(2)
    month = f1.selectbox("Filter Bulan", ["Semua"] + analytics.available_months())
    category = f2.selectbox("Filter Kategori", ["Semua"] + analytics.available_categories())
    view = analytics.filter(month=month, category=category)

    # --- Ringkasan ---
    summary = view.summary()
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Total Pengeluaran", format_rupiah(summary["total_spending"]))
    m2.metric("Total Item", f"{summary['total_items']}")
    m3.metric("Rata-rata Harga Item", format_rupiah(summary["average_item_price"]))
    m4.metric("Jumlah Transaksi", f"{summary['transaction_count']}")

    st.divider()

    # --- Grafik bulanan & kategori ---
    g1, g2 = st.columns(2)
    with g1:
        st.subheader("Pengeluaran Bulanan")
        monthly = view.monthly_spending()
        if monthly.empty:
            st.caption("Tidak ada data.")
        else:
            fig = px.bar(monthly, x="month", y="total", text_auto=".2s")
            fig.update_layout(xaxis_title="Bulan", yaxis_title="Total (Rp)", showlegend=False)
            st.plotly_chart(fig, use_container_width=True)

    with g2:
        st.subheader("Pengeluaran per Kategori")
        by_cat = view.spending_by_category()
        if by_cat.empty:
            st.caption("Tidak ada data.")
        else:
            fig = px.pie(by_cat, names="category", values="total", hole=0.4)
            st.plotly_chart(fig, use_container_width=True)

    # --- Top item ---
    st.subheader("Top 10 Item Pengeluaran")
    top = view.top_items(10)
    if top.empty:
        st.caption("Tidak ada data.")
    else:
        st.dataframe(
            top,
            use_container_width=True,
            hide_index=True,
            column_config={
                "item_name": "Nama Item",
                "total": st.column_config.NumberColumn("Total (Rp)", format="Rp %d"),
                "quantity": st.column_config.NumberColumn("Total Qty", format="%.0f"),
                "count": "Frekuensi",
            },
        )

    # --- Per toko ---
    by_store = view.spending_by_store()
    if not by_store.empty:
        st.subheader("Pengeluaran per Toko")
        st.dataframe(
            by_store,
            use_container_width=True,
            hide_index=True,
            column_config={
                "store_name": "Toko",
                "transactions": "Transaksi",
                "total": st.column_config.NumberColumn("Total (Rp)", format="Rp %d"),
            },
        )

    st.divider()
    st.download_button(
        "⬇️ Download CSV (terfilter)",
        data=view.df.to_csv(index=False).encode("utf-8"),
        file_name="receiptflow_dashboard.csv",
        mime="text/csv",
    )


# --------------------------------------------------------------------------- #
# Main
# --------------------------------------------------------------------------- #
def main() -> None:
    service = get_service()

    with st.sidebar:
        st.title("🧾 ReceiptFlow")
        st.caption(f"v{__version__}")
        page = st.radio(
            "Navigasi",
            ["Scan & Proses", "Riwayat Transaksi", "Dashboard Analytics"],
        )
        st.divider()
        st.caption(
            "Ubah foto struk belanja menjadi spreadsheet otomatis dengan OCR. "
            "Selalu periksa hasil sebelum menyimpan."
        )

    if page == "Scan & Proses":
        page_scan(service)
    elif page == "Riwayat Transaksi":
        page_history(service)
    else:
        page_dashboard(service)


if __name__ == "__main__":
    main()
