import streamlit as st
import pandas as pd
import plotly.express as px
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'data'/'cleaned_delivered_orders.csv.gz'
EXP=ROOT/'data'/'experiment_assignment.csv'
@st.cache_data
def load():
 d=pd.read_csv(DATA,parse_dates=['created_at_ist'])
 a=pd.read_csv(EXP,usecols=['customer_id','experiment_group']).drop_duplicates('customer_id')
 d=d.merge(a,on='customer_id',how='left')
 d['week_label']=d['week'].apply(lambda x:f'Week {int(x)}' if pd.notna(x) else 'Pre-launch')
 return d

st.set_page_config(page_title='Zippto Night Owl',layout='wide')
st.title('Zippto Night Owl | operating dashboard')
st.caption('Cleaned, delivered, non-test orders. All times IST. Night is 00:00–03:59. Contribution includes full night store costs.')
d=load()
with st.sidebar:
 st.header('Filters')
 cities=st.multiselect('City',sorted(d.city_clean.dropna().unique()),default=sorted(d.city_clean.dropna().unique()))
 bands=st.multiselect('Hour band',['Night','Day'],default=['Night','Day'])
 weeks=st.multiselect('Week',sorted(d.week_label.unique(),key=lambda x:(x=='Pre-launch',x)),default=sorted(d.week_label.unique(),key=lambda x:(x=='Pre-launch',x)))
 groups=st.multiselect('Experiment group',sorted(d.experiment_group.dropna().unique()),default=sorted(d.experiment_group.dropna().unique()))
f=d[d.city_clean.isin(cities)&d.band.isin(bands)&d.week_label.isin(weeks)&d.experiment_group.isin(groups)].copy()
if f.empty:
 st.warning('No orders match these filters.'); st.stop()
repeat=float((f.groupby('customer_id').size()>=2).mean())
cm=f.contribution.mean(); aov=f.gmv.mean(); ontime=f.ontime.mean()
c1,c2,c3,c4,c5,c6=st.columns(6)
c1.metric('Orders',f'{len(f):,}')
c2.metric('GMV',f'₹{f.gmv.sum():,.0f}')
c3.metric('AOV',f'₹{aov:,.2f}')
c4.metric('Contribution / order',f'₹{cm:,.2f}')
c5.metric('Repeat rate',f'{repeat:.1%}')
c6.metric('On time',f'{ontime:.1%}')
left,right=st.columns(2)
byweek=f.groupby(['week_label','band'],observed=True).agg(orders=('order_id','size'),gmv=('gmv','sum'),contribution=('contribution','mean'),aov=('gmv','mean'),ontime=('ontime','mean')).reset_index()
with left:
 st.subheader('Orders and contribution by week')
 st.plotly_chart(px.bar(byweek,x='week_label',y='orders',color='band',barmode='group'),use_container_width=True)
with right:
 st.subheader('Contribution per order by city')
 city=f.groupby(['city_clean','band'],observed=True).contribution.mean().reset_index()
 st.plotly_chart(px.bar(city,x='city_clean',y='contribution',color='band',barmode='group',labels={'city_clean':'City','contribution':'₹ / order'}),use_container_width=True)

st.subheader('Experiment group')
ex=f.groupby('experiment_group').agg(orders=('order_id','size'),gmv=('gmv','sum'),aov=('gmv','mean'),margin_per_order=('contribution','mean'),repeat_rate=('customer_id',lambda x:(x.value_counts()>=2).mean()),on_time=('ontime','mean')).reset_index()
st.dataframe(ex,use_container_width=True,hide_index=True)
st.subheader('Drill-down orders')
cols=['order_id','created_at_ist','city_clean','band','experiment_group','gmv','refund_gmv','discount','delivery_fee','net_revenue','rider_cost','packaging_cost','night_store_alloc','contribution','ontime']
st.dataframe(f[cols].sort_values('created_at_ist',ascending=False),use_container_width=True,hide_index=True,height=420)

