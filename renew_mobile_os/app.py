from datetime import date
import pandas as pd
import streamlit as st
from database import connect, initialize_database, recalculate_buy_box
from ebay_api import EbayConfigurationError, search_active_listings

st.set_page_config(page_title="Renew Mobile OS",page_icon="📱",layout="wide")
initialize_database()
STATUS=["Sourcing","In Repair","Ready to List","Listed","Sold","Returned","Parts"]
COND=["New","Excellent","Good","Fair","Poor","Parts Only","Unknown"]
LOCK=["Factory Unlocked","Carrier Unlocked","AT&T","T-Mobile","Verizon","Locked/Unknown","Wi-Fi Only"]

def df(q,p=()):
    with connect() as c: return pd.read_sql_query(q,c,params=p)
def money(v): return f"${v:,.2f}"

st.sidebar.title("📱 Renew Mobile OS")
page=st.sidebar.radio("Navigation",["Dashboard","Buy Box","Inventory","eBay Scanner","Settings"])

if page=="Dashboard":
    st.title("Renew Mobile Dashboard")
    inv=df("SELECT * FROM inventory"); bb=df("SELECT * FROM buy_box ORDER BY brand,model,storage")
    if inv.empty: units=cost=projected=profit=0
    else:
        inv["total_cost"]=inv[["purchase_price","tax_fees","repair_cost","accessories_cost"]].fillna(0).sum(axis=1)
        inv["fees"]=inv["actual_sale_price"].fillna(0)*inv["marketplace_fee_rate"].fillna(0)
        inv["profit"]=inv["actual_sale_price"].fillna(0)-inv["fees"]-inv["shipping_cost"].fillna(0)-inv["total_cost"]
        openi=inv[inv["status"]!="Sold"]; units=len(openi); cost=openi["total_cost"].sum(); projected=openi["target_sale_price"].fillna(0).sum(); profit=inv.loc[inv["status"]=="Sold","profit"].sum()
    a,b,c,d=st.columns(4); a.metric("Units",int(units)); b.metric("Inventory cost",money(cost)); c.metric("Projected revenue",money(projected)); d.metric("Realized profit",money(profit))
    st.subheader("Current Buy Box")
    st.dataframe(bb[["brand","model","storage","condition","estimated_sale_price","max_buy_price"]],use_container_width=True,hide_index=True)

elif page=="Buy Box":
    st.title("Buy Box Decision Engine")
    bb=df("SELECT * FROM buy_box ORDER BY brand,model,storage")
    labels=(bb["brand"]+" "+bb["model"]+" "+bb["storage"]+" — "+bb["condition"]).tolist()
    label=st.selectbox("Device",labels); row=bb.iloc[labels.index(label)]
    a,b,c=st.columns(3); offer=a.number_input("Seller asking price",min_value=0.0,step=5.0); repair=b.number_input("Estimated repair cost",min_value=0.0,step=5.0); extra=c.number_input("Other costs",min_value=0.0,step=5.0)
    adj=max(0,row["max_buy_price"]-repair-extra); sale=row["estimated_sale_price"]; exp=sale*(1-0.135)-8-offer-repair-extra; roi=exp/max(offer+repair+extra,1)
    if offer<=adj: st.success("🟢 BUY")
    elif offer<=adj*1.12: st.warning(f"🟡 NEGOTIATE to {money(adj)} or less")
    else: st.error("🔴 PASS")
    m1,m2,m3,m4=st.columns(4); m1.metric("Estimated resale",money(sale)); m2.metric("Adjusted max buy",money(adj)); m3.metric("Expected profit",money(exp)); m4.metric("Expected ROI",f"{roi:.1%}")
    st.divider(); st.subheader("Add/update market research")
    with st.form("bb"):
        x1,x2,x3=st.columns(3); brand=x1.text_input("Brand","Apple"); model=x2.text_input("Model"); storage=x3.text_input("Storage","128GB")
        x4,x5=st.columns(2); lock=x4.selectbox("Carrier/Lock",LOCK); cond=x5.selectbox("Condition",COND,index=2)
        x6,x7,x8=st.columns(3); low=x6.number_input("Sold low",min_value=0.0); med=x7.number_input("Sold median",min_value=0.0); high=x8.number_input("Sold high",min_value=0.0)
        save=st.form_submit_button("Save")
    if save and model:
        with connect() as c:
            c.execute("""INSERT INTO buy_box(brand,model,storage,carrier_lock,condition,sold_low,sold_median,sold_high) VALUES (?,?,?,?,?,?,?,?) ON CONFLICT(brand,model,storage,carrier_lock,condition) DO UPDATE SET sold_low=excluded.sold_low,sold_median=excluded.sold_median,sold_high=excluded.sold_high,updated_at=CURRENT_TIMESTAMP""",(brand,model,storage,lock,cond,low,med,high)); recalculate_buy_box(c)
        st.success("Buy Box updated"); st.rerun()

elif page=="Inventory":
    st.title("Inventory Tracker")
    with st.expander("Add inventory item",expanded=True):
        with st.form("inv"):
            a1,a2,a3,a4=st.columns(4); acquired=a1.date_input("Date acquired",date.today()); brand=a2.text_input("Brand","Apple"); model=a3.text_input("Model"); storage=a4.text_input("Storage","128GB")
            b1,b2,b3,b4=st.columns(4); carrier=b1.selectbox("Carrier/Lock",LOCK); cond=b2.selectbox("Condition",COND,index=2); source=b3.text_input("Source","Local"); last4=b4.text_input("IMEI/Serial last 4",max_chars=4)
            c1,c2,c3,c4=st.columns(4); purchase=c1.number_input("Purchase price",min_value=0.0); taxes=c2.number_input("Tax/fees",min_value=0.0); repair=c3.number_input("Repair cost",min_value=0.0); acc=c4.number_input("Accessories",min_value=0.0)
            d1,d2,d3=st.columns(3); target=d1.number_input("Target sale price",min_value=0.0); status=d2.selectbox("Status",STATUS); notes=d3.text_input("Notes")
            submit=st.form_submit_button("Add item")
        if submit and model:
            with connect() as c:
                nid=c.execute("SELECT COALESCE(MAX(id),0)+1 n FROM inventory").fetchone()["n"]; code=f"RM-{nid:04d}"
                c.execute("""INSERT INTO inventory(inventory_code,acquired_date,brand,model,storage,carrier_lock,condition,serial_last4,source,purchase_price,tax_fees,repair_cost,accessories_cost,target_sale_price,status,notes) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",(code,acquired.isoformat(),brand,model,storage,carrier,cond,last4,source,purchase,taxes,repair,acc,target,status,notes))
            st.success(f"Added {code}"); st.rerun()
    inv=df("SELECT * FROM inventory ORDER BY id DESC")
    if inv.empty: st.info("No inventory yet")
    else: st.dataframe(inv,use_container_width=True,hide_index=True)

elif page=="eBay Scanner":
    st.title("eBay Active Listing Scanner")
    st.caption("Official Browse API for active listings; sold comparables remain manual in this MVP.")
    q=st.text_input("Search query","Apple iPhone 13 128GB factory unlocked good"); limit=st.slider("Results",5,100,30)
    if st.button("Scan eBay"):
        try:
            results=search_active_listings(q,limit)
            if not results: st.warning("No listings found")
            else:
                data=pd.DataFrame(results).sort_values("total_price")
                st.dataframe(data,use_container_width=True,hide_index=True,column_config={"item_url":st.column_config.LinkColumn("Listing")})
        except EbayConfigurationError as e: st.error(str(e))
        except Exception as e: st.exception(e)

else:
    st.title("Settings")
    st.dataframe(df("SELECT key,value FROM settings ORDER BY key"),use_container_width=True,hide_index=True)
    with st.form("set"):
        fee=st.number_input("Marketplace fee rate",value=0.135,format="%.3f"); ship=st.number_input("Default shipping",value=8.0); profit=st.number_input("Minimum target profit",value=75.0); roi=st.number_input("Minimum target ROI",value=0.25,format="%.2f"); save=st.form_submit_button("Save")
    if save:
        vals={"marketplace_fee_rate":fee,"default_shipping":ship,"minimum_profit":profit,"minimum_roi":roi}
        with connect() as c:
            c.executemany("INSERT INTO settings(key,value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",[(k,str(v)) for k,v in vals.items()]); recalculate_buy_box(c)
        st.success("Saved"); st.rerun()
