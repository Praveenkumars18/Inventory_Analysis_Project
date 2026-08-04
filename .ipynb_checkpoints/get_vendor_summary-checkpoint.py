import pandas as pd
import numpy as np
import logging
from sqlalchemy import create_engine

# --------------------------------------------------
# Logging Configuration
# --------------------------------------------------

logging.basicConfig(
    filename="logs/get_vendor_summary.log",
    level=logging.DEBUG,
    format="%(asctime)s - %(levelname)s - %(message)s",
    filemode="a"
)

# --------------------------------------------------
# Create Vendor Summary
# --------------------------------------------------

def create_vendor_summary(conn):

    vendor_sales_summary = pd.read_sql_query("""

    WITH FreightSummary AS
    (
        SELECT
            VendorNumber,
            SUM(Freight) AS FreightCost
        FROM vendor_invoice
        GROUP BY VendorNumber
    ),

    PurchaseSummary AS
    (
        SELECT

            p.VendorNumber,
            p.VendorName,
            p.Brand,
            p.Description,
            p.PurchasePrice,
            pp.Price AS ActualPrice,
            pp.Volume,

            SUM(p.Quantity) AS TotalPurchaseQuantity,
            SUM(p.Dollars) AS TotalPurchaseDollars

        FROM purchases p

        JOIN purchase_prices pp
        ON p.Brand = pp.Brand

        WHERE p.PurchasePrice > 0

        GROUP BY

            p.VendorNumber,
            p.VendorName,
            p.Brand,
            p.Description,
            p.PurchasePrice,
            pp.Price,
            pp.Volume
    ),

    SalesSummary AS
    (
        SELECT

            VendorNo,
            Brand,

            SUM(SalesQuantity) AS TotalSalesQuantity,
            SUM(SalesDollars) AS TotalSalesDollars,
            SUM(SalesPrice) AS TotalSalesPrice,
            SUM(ExciseTax) AS TotalExciseTax

        FROM sales

        GROUP BY
            VendorNo,
            Brand
    )

    SELECT

        ps.VendorNumber,
        ps.VendorName,
        ps.Brand,
        ps.Description,
        ps.PurchasePrice,
        ps.ActualPrice,
        ps.Volume,
        ps.TotalPurchaseQuantity,
        ps.TotalPurchaseDollars,

        ss.TotalSalesQuantity,
        ss.TotalSalesDollars,
        ss.TotalSalesPrice,
        ss.TotalExciseTax,

        fs.FreightCost

    FROM PurchaseSummary ps

    LEFT JOIN SalesSummary ss
        ON ps.VendorNumber = ss.VendorNo
        AND ps.Brand = ss.Brand

    LEFT JOIN FreightSummary fs
        ON ps.VendorNumber = fs.VendorNumber

    ORDER BY ps.TotalPurchaseDollars DESC

    """, conn)

    return vendor_sales_summary


# --------------------------------------------------
# Clean Data
# --------------------------------------------------

def clean_data(df):

    logging.info("Cleaning Data")

    df["Volume"] = df["Volume"].astype(float)

    df.fillna(0, inplace=True)

    df["VendorName"] = df["VendorName"].str.strip()
    df["Description"] = df["Description"].str.strip()

    df["GrossProfit"] = (
        df["TotalSalesDollars"]
        - df["TotalPurchaseDollars"]
    )

    df["ProfitMargin"] = np.where(
        df["TotalSalesDollars"] == 0,
        0,
        (df["GrossProfit"] / df["TotalSalesDollars"]) * 100
    )

    df["StockTurnover"] = np.where(
        df["TotalPurchaseQuantity"] == 0,
        0,
        df["TotalSalesQuantity"] / df["TotalPurchaseQuantity"]
    )

    df["SalesToPurchaseRatio"] = np.where(
        df["TotalPurchaseDollars"] == 0,
        0,
        df["TotalSalesDollars"] / df["TotalPurchaseDollars"]
    )

    df.replace([np.inf, -np.inf], 0, inplace=True)

    return df


# --------------------------------------------------
# Save Data into MySQL
# --------------------------------------------------

def ingest_db(df, table_name, conn):

    df.to_sql(
        table_name,
        con=conn,
        if_exists="replace",
        index=False
    )

    logging.info(f"{table_name} created successfully")


# --------------------------------------------------
# Main Function
# --------------------------------------------------

if __name__ == "__main__":

    engine = create_engine(
        "mysql+pymysql://root:root@localhost/inventory_db"
    )

    conn = engine.connect()

    logging.info("Creating Vendor Summary")

    summary_df = create_vendor_summary(conn)

    logging.info(summary_df.head())

    clean_df = clean_data(summary_df)

    logging.info(clean_df.head())

    ingest_db(
        clean_df,
        "vendor_sales_summary",
        conn
    )

    logging.info("Completed Successfully")

    conn.close()