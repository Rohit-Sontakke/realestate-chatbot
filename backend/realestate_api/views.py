# from django.shortcuts import render

# realestate_api/views.py
import os, re
from pathlib import Path
import pandas as pd
import numpy as np
from django.conf import settings
from rest_framework.decorators import api_view, parser_classes
from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework.response import Response
from rest_framework import status

UPLOAD_DIR = Path(settings.MEDIA_ROOT) / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
DEFAULT_SAMPLE = Path(settings.BASE_DIR) / "sample_data.xlsx"


# ----------------------------
# 🔍 COLUMN AUTO-DETECTOR (UPDATED)
# ----------------------------
def detect_columns(df):
    cols = {c.lower().strip(): c for c in df.columns}

    def find(keywords):
        for k, orig in cols.items():
            for kw in keywords:
                if kw in k:  # Match by keyword
                    return orig
        return None

    return (
        find(['area', 'final location', 'locality', 'location', 'neighborhood', 'place']),
        find(['year', 'yr', 'date']),
        find(['price', 'total_sales - igr', 'total sales', 'sales', 'cost', 'amount', 'value', 'rate', 'avg']),
        find(['demand', 'total sold - igr', 'sold', 'units', 'requests', 'inquiries'])
    )


# ----------------------------
# DATA LOADER
# ----------------------------
def load_excel_from_path(path):
    return pd.read_excel(path, engine='openpyxl')

def load_dataset(uploaded_file=None):
    if uploaded_file is not None:
        fname = re.sub(r'[^A-Za-z0-9_.-]', '_', uploaded_file.name)
        dest = UPLOAD_DIR / fname
        with open(dest, 'wb') as f:
            for chunk in uploaded_file.chunks():
                f.write(chunk)
        (UPLOAD_DIR / "last_uploaded.txt").write_text(str(dest))
        df = load_excel_from_path(dest)
    else:
        last = UPLOAD_DIR / "last_uploaded.txt"
        if last.exists():
            p = Path(last.read_text().strip())
            df = load_excel_from_path(p) if p.exists() else load_excel_from_path(DEFAULT_SAMPLE)
        else:
            df = load_excel_from_path(DEFAULT_SAMPLE)

    df.columns = [str(c).strip() for c in df.columns]  # Normalize column names
    return df


# ----------------------------
# TABLE FORMATTER
# ----------------------------
def make_table_rows(df, cols=None, limit=500):
    df2 = df.copy()
    if cols:
        df2 = df2[cols]
    df2 = df2.fillna('')
    return df2.head(limit).to_dict(orient='records')


# ---------------------------------------------------------
# API 1: UPLOAD FILE
# ---------------------------------------------------------
@api_view(['POST'])
@parser_classes([MultiPartParser, FormParser])
def upload_file(request):
    f = request.FILES.get('file')
    if not f:
        return Response({'error': 'Upload form field "file" missing.'}, status=status.HTTP_400_BAD_REQUEST)

    try:
        df = load_dataset(f)
        preview = make_table_rows(df, limit=50)
        return Response({'status': 'ok', 'preview': preview})
    except Exception as e:
        return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


# ---------------------------------------------------------
# API 2: AREA QUERY (UPDATED)
# ---------------------------------------------------------
@api_view(['GET'])
def query_area(request):
    area = request.query_params.get('area', '').strip()
    compare = request.query_params.get('compare', '').strip()
    years = request.query_params.get('years', None)

    try:
        df = load_dataset(None)
    except Exception as e:
        return Response({'error': f'Could not load dataset: {str(e)}'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    area_col, year_col, price_col, demand_col = detect_columns(df)
    if not area_col or not year_col or not price_col:
        return Response({
            'error': f'Dataset missing required columns.',
            'detected': {
                'area': area_col,
                'year': year_col,
                'price': price_col,
                'demand': demand_col
            }
        }, status=status.HTTP_400_BAD_REQUEST)

    # Handle multiple areas
    if compare:
        areas = [a.strip() for a in re.split(r',| and |;', compare) if a.strip()]
    elif area:
        areas = [area]
    else:
        return Response({'error': "Provide 'area' or 'compare' query parameter."}, status=status.HTTP_400_BAD_REQUEST)

    # Convert year column properly
    try:
        df[year_col] = pd.to_numeric(df[year_col], errors='coerce')
    except:
        pass

    labels = sorted(df[year_col].dropna().unique())
    if years:
        try:
            years = int(years)
            labels = sorted(labels)[-years:]
        except:
            pass

    labels_str = [str(int(x)) if not pd.isna(x) else str(x) for x in labels]
    datasets = []

    for a in areas:
        mask = df[area_col].astype(str).str.contains(re.escape(a), case=False, na=False)
        sub = df[mask]
        if sub.empty:
            data = [None] * len(labels)
        else:
            grouped = sub.groupby(year_col)[price_col].mean().reindex(labels)
            data = [None if pd.isna(x) else float(x) for x in grouped.tolist()]
        datasets.append({'label': a, 'data': data})

    chart = {'labels': labels_str, 'datasets': datasets}
    pattern = "|".join([re.escape(a) for a in areas])
    mask = df[area_col].astype(str).str.contains(pattern, case=False, na=False)
    table = make_table_rows(df[mask], limit=500)

    # ----------------------------
    # 🧠 FIXED SUMMARY SECTION
    # ----------------------------
    parts = []
    for a in areas:
        mask = df[area_col].astype(str).str.contains(re.escape(a), case=False, na=False)
        sub = df[mask]

        if sub.empty:
            parts.append(f"No data for {a}.")
            continue

        avg_price = sub[price_col].mean()

        # FIX FORMATTING
        if pd.isna(avg_price):
            price_str = "N/A"
        else:
            price_str = f"{avg_price:.0f}"

        try:
            s = sub.groupby(year_col)[price_col].mean().sort_index()
            trend = "increasing" if len(s) >= 2 and s.iloc[-1] > s.iloc[0] else ("stable" if len(s) >= 1 else "N/A")
        except:
            trend = "N/A"

        parts.append(f"{a}: avg price ≈ {price_str}; trend: {trend}.")

    summary = " ".join(parts)

    return Response({
        'summary': summary,
        'chart': chart,
        'table': table,
        'meta': {
            'area_column': area_col,
            'year_column': year_col,
            'price_column': price_col,
            'demand_column': demand_col
        }
    })
