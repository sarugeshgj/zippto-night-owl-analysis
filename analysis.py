import pandas as pd, numpy as np, json, zipfile, io
from pathlib import Path
from scipy import stats
from datetime import date

OUT=Path(__file__).resolve().parent
ZIP=OUT/'data'/'source_dataset.zip'
with zipfile.ZipFile(ZIP) as z:
    def read_csv(name): return pd.read_csv(io.BytesIO(z.read(name)))
    orders=read_csv('orders.csv')
    customers=read_csv('customers.csv')
    stores=read_csv('stores.csv')
    assign=read_csv('experiment_assignment.csv')
    costs=json.loads(z.read('cost_sheet.json'))
    rider=read_csv('cost_rider_by_hour.csv').set_index('hour').rider_cost_per_order
raw_n=len(orders)
# Timestamp contract: legacy_pos rows carry a terminal Z and are UTC; app timestamps are IST wall time.
orders['created_at_ist']=pd.to_datetime(orders.created_at.str.replace(r'Z$','',regex=True),errors='coerce')
orders.loc[orders.source_system.eq('legacy_pos'),'created_at_ist'] += pd.Timedelta(hours=5,minutes=30)
# Normalize the planted city aliases.
city_map={'Bengaluru':'Bengaluru','Bangalore':'Bengaluru','BLR':'Bengaluru','bengaluru ':'Bengaluru',
          'Mumbai':'Mumbai','mumbai':'Mumbai','Bombay':'Mumbai','Gurugram':'Gurugram','gurugram':'Gurugram','Gurgaon':'Gurugram',
          'Hyderabad':'Hyderabad','hyderabad ':'Hyderabad','Hyd':'Hyderabad'}
orders['city_clean']=orders.city.map(city_map)
orders['city_clean']=orders.city_clean.fillna(orders.city.str.strip().str.title().replace({'Bangalore':'Bengaluru','Bombay':'Mumbai','Blr':'Bengaluru','Hyd':'Hyderabad','Gurgaon':'Gurugram'}))
# Duplicates are repeated order_id rows; keep first occurrence.
dup=orders.order_id.duplicated(keep='first')
dedup=orders.loc[~dup].copy()
refund=dedup[dedup.status.eq('REFUNDED')].copy()
base=dedup[(dedup.status.eq('DELIVERED')) & (~dedup.is_test.astype(bool))].copy()
# Since refund records are separate negative rows and can link via base id before -R suffix.
refund['base_order_id']=refund.order_id.str.replace(r'-R$','',regex=True)
refunds=refund.groupby('base_order_id',as_index=False).gmv.sum().rename(columns={'gmv':'refund_gmv'})
base=base.merge(refunds,left_on='order_id',right_on='base_order_id',how='left').drop(columns=['base_order_id'])
base['refund_gmv']=base.refund_gmv.fillna(0).abs()
base['net_gmv']=base.gmv-base.refund_gmv
base['hour']=base.created_at_ist.dt.hour
base['band']=np.where(base.hour.lt(4),'Night','Day')
base['since_launch']=base.created_at_ist.ge(pd.Timestamp('2026-09-28'))
base['week']=((base.created_at_ist-pd.Timestamp('2026-09-28')).dt.days//7+1).astype('Int64')
base['ontime']=base.delivered_minutes.le(base.promised_minutes)
base['net_revenue']=costs['gross_margin_on_goods']*(base.net_gmv-base.discount)+base.delivery_fee
base['rider_cost']=base.hour.map(rider)
base['packaging_cost']=costs['packaging_cost_per_order']
launch=base[base.since_launch].copy()
# Costs across every calendar night from launch through the last timestamp day, and every night-enabled store.
end_date=orders.created_at_ist.max().normalize()
nights=pd.date_range('2026-09-28',end_date,freq='D')
enabled=stores[stores.night_enabled.astype(str).str.lower().eq('true')]
store_city=enabled[['store_id','city']].copy(); store_city['city']=store_city.city.str.strip().str.title().replace({'Bangalore':'Bengaluru'})
nightcost_total=len(enabled)*len(nights)*costs['night_store_cost_per_store_per_night_inr']
night_store_cost_city=store_city.groupby('city').size()*len(nights)*costs['night_store_cost_per_store_per_night_inr']
# Allocate each enabled store's fixed cost across orders in that store-night.
launch['store_city']=launch.store_id.map(stores.set_index('store_id').city)
launch['store_city']=launch.store_city.str.strip().str.title().replace({'Bangalore':'Bengaluru'})
launch['night_store_alloc']=0.0
launch['night_date']=launch.created_at_ist.dt.normalize()
enabled_ids=set(enabled.store_id)
night_mask=launch.band.eq('Night') & launch.store_id.isin(enabled_ids)
store_night_counts=launch.loc[night_mask].groupby(['store_id','night_date']).size()
for (store_id, night_date), cnt in store_night_counts.items():
    m=night_mask & launch.store_id.eq(store_id) & launch.night_date.eq(night_date)
    launch.loc[m,'night_store_alloc']=costs['night_store_cost_per_store_per_night_inr']/cnt
# Empty store-nights remain in the complete fixed-cost ledger below.
expected_store_nights=len(enabled)*len(nights)
active_store_nights=len(store_night_counts)
empty_store_nights=expected_store_nights-active_store_nights
empty_cost=float(empty_store_nights*costs['night_store_cost_per_store_per_night_inr'])
# Empty nights have no same-night orders, so spread those fixed costs across
# launch night orders in the same city while preserving the complete city ledger.
active_by_city=(launch.loc[night_mask,['store_city','store_id','night_date']]
                .drop_duplicates().groupby('store_city').size())
for c, store_count in store_city.groupby('city').size().items():
    active_count=int(active_by_city.get(c,0))
    city_empty=max(0,int(store_count*len(nights)-active_count))
    cmask=launch.band.eq('Night') & launch.store_city.eq(c)
    city_n=int(cmask.sum())
    if city_n:
        launch.loc[cmask,'night_store_alloc'] += city_empty*costs['night_store_cost_per_store_per_night_inr']/city_n
launch['contribution']=launch.net_revenue-launch.rider_cost-launch.packaging_cost-launch.night_store_alloc

# KPI summaries
allcity=launch.groupby('city_clean').agg(orders=('order_id','size'),gmv=('gmv','sum'),refunds=('refund_gmv','sum'),net_gmv=('net_gmv','sum')).sort_values('net_gmv',ascending=False)
night=launch[launch.band.eq('Night')]; day=launch[launch.band.eq('Day')]
byband=launch.groupby('band').agg(orders=('order_id','size'),gmv=('gmv','sum'),refunds=('refund_gmv','sum'),aov=('gmv','mean'),ontime=('ontime','mean'),net_revenue=('net_revenue','sum'),rider=('rider_cost','sum'),packaging=('packaging_cost','sum'),store_cost=('night_store_alloc','sum'),contribution=('contribution','sum'))
# Empty store-night costs have been spread over that city's launch night orders above.
byband['cm_per_order']=byband.contribution/byband.orders
byband['refund_rate']=byband.refunds/byband.gmv
citynight=launch[launch.band.eq('Night')].groupby('city_clean').agg(orders=('order_id','size'),rev=('net_revenue','sum'),rider=('rider_cost','sum'),pack=('packaging_cost','sum'),allocated_store=('night_store_alloc','sum'))
for c,n in night_store_cost_city.items():
 if c not in citynight.index: citynight.loc[c]=[0,0,0,0,0]
 citynight.loc[c,'allocated_store'] += n-citynight.loc[c,'allocated_store']
citynight['cm']=citynight.rev-citynight.rider-citynight.pack-citynight.allocated_store
citynight['cm_per_order']=citynight.cm/citynight.orders.replace(0,np.nan)

# Repeat rate
repeat=night.groupby('customer_id').size()
repeat_rate=float((repeat>=2).mean())

# Experiment. Assigned users form denominator; post-launch outcomes are aggregated by customer.
exp=assign[['customer_id','experiment_group']].drop_duplicates('customer_id')
post=launch.merge(exp,on='customer_id',how='inner')
nightpost=post[post.band.eq('Night')]
customer=exp.merge(post.groupby('customer_id').agg(orders=('order_id','size'),gmv=('gmv','sum'),discount=('discount','sum'),margin=('contribution','sum')),on='customer_id',how='left').fillna(0)
nightuser=nightpost.groupby('customer_id').agg(night_orders=('order_id','size'),night_gmv=('gmv','sum'),night_margin=('contribution','sum'))
customer=customer.merge(nightuser,on='customer_id',how='left').fillna(0)
customer['converted']=(customer.orders>0).astype(int)
customer['night_converted']=(customer.night_orders>0).astype(int)
# night AOV among orders, margin/order among night orders; frequency and conversion ITT per assigned user.
metrics={
 'conversion':('converted','mean'), 'orders_per_user':('orders','mean'),'night_orders_per_user':('night_orders','mean'),
 'night_conversion':('night_converted','mean')}
exp_summ=customer.groupby('experiment_group').agg(**{k:pd.NamedAgg(column=v[0],aggfunc=v[1]) for k,v in metrics.items()})
exp_order=post.groupby('experiment_group').agg(aov=('gmv','mean'),margin_per_order=('contribution','mean'))
exp_summ=exp_summ.join(exp_order)
# Randomization balance using customer city and pre-period order counts.
pre=base[base.created_at_ist.lt(pd.Timestamp('2026-09-28'))].groupby('customer_id').size().rename('pre_orders')
balance=exp.merge(customers[['customer_id','city']],on='customer_id',how='left').merge(pre,on='customer_id',how='left').fillna({'pre_orders':0})
citytab=pd.crosstab(balance.city,balance.experiment_group)
# p-values + user-level bootstrap percentile CI for mean difference treated-control.
def bootdiff(a,b,B=4000):
 a=np.asarray(a,float); b=np.asarray(b,float); rng=np.random.default_rng(7)
 diffs=np.empty(B)
 for i in range(B): diffs[i]=rng.choice(a,len(a),replace=True).mean()-rng.choice(b,len(b),replace=True).mean()
 return [float(np.quantile(diffs,.025)),float(np.quantile(diffs,.975))]
exptest={}
for col in ['converted','orders','night_orders','night_converted']:
 a=customer.loc[customer.experiment_group.eq('free_delivery'),col].to_numpy(); b=customer.loc[customer.experiment_group.eq('control'),col].to_numpy()
 test=stats.ttest_ind(a,b,equal_var=False)
 exptest[col]={'free':float(a.mean()),'control':float(b.mean()),'difference':float(a.mean()-b.mean()),'ci95':bootdiff(a,b),'p_value':float(test.pvalue)}
# AOV and margin per order are order-level descriptives; use customer-cluster bootstrap on customer means among buyers.
# Use customer averages including zero-order assigned customers for causal margin/order? Inference uses margin per assigned user, valid ITT.
for col in ['margin','gmv']:
 a=customer.loc[customer.experiment_group.eq('free_delivery'),col if col=='margin' else 'gmv'].to_numpy() if col=='margin' else customer.loc[customer.experiment_group.eq('free_delivery'),'margin'].to_numpy()
# margin ITT already from margin/customer.
a=customer.loc[customer.experiment_group.eq('free_delivery'),'margin'].to_numpy(); b=customer.loc[customer.experiment_group.eq('control'),'margin'].to_numpy()
exptest['margin_per_assigned_user']={'free':float(a.mean()),'control':float(b.mean()),'difference':float(a.mean()-b.mean()),'ci95':bootdiff(a,b),'p_value':float(stats.ttest_ind(a,b,equal_var=False).pvalue)}
weeks=post[post.band.eq('Night')].groupby(['week','experiment_group']).agg(orders=('order_id','size'),users=('customer_id','nunique')).reset_index()
week_assigned=customer.groupby('experiment_group').size().to_dict()
weeks['orders_per_assigned_user']=weeks.apply(lambda r:r.orders/week_assigned[r.experiment_group],axis=1)
# Customer-clustered conditional AOV and contribution/order comparisons among post-launch buyers.
post_user=post.groupby(['customer_id','experiment_group']).agg(aov=('gmv','mean'),cm_order=('contribution','mean')).reset_index()
for col in ['aov','cm_order']:
 a=post_user.loc[post_user.experiment_group.eq('free_delivery'),col].to_numpy(); b=post_user.loc[post_user.experiment_group.eq('control'),col].to_numpy()
 exptest[col]={'free':float(a.mean()),'control':float(b.mean()),'difference':float(a.mean()-b.mean()),'ci95':bootdiff(a,b),'p_value':float(stats.ttest_ind(a,b,equal_var=False).pvalue),'interpretation':'conditional on at least one delivered order; descriptive, not an ITT effect'}
# Complete week-by-week denominator (all assigned users), including zeros for non-ordering users.
weekly=[]
for w in sorted(post.week.dropna().unique()):
 wk=post[post.week.eq(w)&post.band.eq('Night')].groupby(['customer_id','experiment_group']).size().rename('orders').reset_index()
 x=exp[['customer_id','experiment_group']].merge(wk,on=['customer_id','experiment_group'],how='left').fillna({'orders':0})
 f=x.loc[x.experiment_group.eq('free_delivery'),'orders'].to_numpy(); c=x.loc[x.experiment_group.eq('control'),'orders'].to_numpy()
 weekly.append({'week':int(w),'free':float(f.mean()),'control':float(c.mean()),'lift_pct':float((f.mean()/c.mean()-1)*100),'ci95':bootdiff(f,c),'p_value':float(stats.ttest_ind(f,c,equal_var=False).pvalue)})

# Bonus: daytime spillover for night users; simple 8-week linear forecast with prediction interval.
night_ids=set(night.customer_id.unique())
night_user_ids=set(launch.loc[launch.band.eq('Night'),'customer_id'])
users_all=set(launch.customer_id.unique())
day_orders=launch[launch.band.eq('Day')].groupby('customer_id').size()
spill={'night_user_count':len(night_user_ids),'other_ordering_user_count':len(users_all-night_user_ids),
       'day_orders_per_night_user':float(day_orders.reindex(list(night_user_ids),fill_value=0).mean()),
       'day_orders_per_other_user':float(day_orders.reindex(list(users_all-night_user_ids),fill_value=0).mean())}
weekly_counts=night.groupby('week').size().reindex(range(1,9),fill_value=0).astype(float)
x=np.arange(1,9,dtype=float); y=weekly_counts.to_numpy(); reg=stats.linregress(x,y)
forecast=[]
for fw in range(9,13):
 pred=float(reg.intercept+reg.slope*fw)
 resid=y-(reg.intercept+reg.slope*x); s=float(np.sqrt(np.sum(resid**2)/(len(x)-2)))
 sepred=s*np.sqrt(1+1/len(x)+(fw-x.mean())**2/np.sum((x-x.mean())**2))
 delta=float(stats.t.ppf(.975,len(x)-2)*sepred)
 forecast.append({'week':fw,'forecast_orders':max(0,round(pred)),'lower_95':max(0,round(pred-delta)),'upper_95':max(0,round(pred+delta))})
# data quality ledger
q={
 'raw_rows':raw_n,'duplicate_rows_removed':int(dup.sum()),'unique_rows':len(dedup),
 'utc_stamped_rows':int(orders.created_at.astype(str).str.endswith('Z').sum()),'utc_converted_rows':int(orders.source_system.eq('legacy_pos').sum()),
 'city_variant_rows':int(orders.city.isin(['Bangalore','BLR','bengaluru ','mumbai','Bombay','Gurgaon','gurugram','hyderabad ','Hyd']).sum()),
 'tests_raw':int(orders.is_test.astype(bool).sum()),'tests_after_dedup':int(dedup.is_test.astype(bool).sum()),
 'refund_rows_raw':int(orders.status.eq('REFUNDED').sum()),'refund_rows_after_dedup':len(refund),'cancelled_after_dedup':int(dedup.status.eq('CANCELLED').sum()),
 'delivered_after_dedup':int(dedup.status.eq('DELIVERED').sum()),'delivered_clean':len(base),
 'refunds_linked':int((base.refund_gmv>0).sum()), 'refund_rows_unlinked':int(len(refund)-refund.base_order_id.isin(base.order_id).sum()),
 'night_enabled_stores':int(len(enabled)),'calendar_nights_since_launch':len(nights),'night_store_cost_total':float(nightcost_total),'active_store_nights':int(active_store_nights),'empty_store_nights':int(empty_store_nights),'empty_store_night_cost':empty_cost,
 'launch_orders':len(launch),'launch_night_orders':len(night),'launch_day_orders':len(day),
}
# Output clean data and result payload, including all fields consumed by the dashboard.
base['night_store_alloc']=0.0
base['contribution']=base.net_revenue-base.rider_cost-base.packaging_cost
allocation=launch.set_index('order_id')[['night_store_alloc','contribution']]
base=base.set_index('order_id')
base.loc[allocation.index,['night_store_alloc','contribution']]=allocation
base=base.reset_index()
base.to_csv(OUT/'data'/'cleaned_delivered_orders.csv.gz',index=False,compression='gzip')
results={'quality':q,'all16_clean_delivered':len(base),'net_gmv_by_city':allcity.reset_index().to_dict('records'),
 'night_share':len(night)/len(launch),'aov_night':float(night.gmv.mean()),'aov_day':float(day.gmv.mean()),
 'ontime_night':float(night.ontime.mean()),'ontime_day':float(day.ontime.mean()),'bands':byband.reset_index().to_dict('records'),
 'night_city_margin':citynight.reset_index().to_dict('records'),'repeat_rate':repeat_rate,
 'refund_rate_night':float(night.refund_gmv.sum()/night.gmv.sum()),'refund_rate_day':float(day.refund_gmv.sum()/day.gmv.sum()),
 'experiment_summary':exp_summ.reset_index().to_dict('records'),'experiment_tests':exptest,'balance_city_counts':citytab.to_dict(),
 'pre_orders_by_group':balance.groupby('experiment_group').pre_orders.mean().to_dict(),'weekly_night':weeks.to_dict('records'),'weekly_experiment':weekly,
 'experiment_users':int(len(exp)),'end_date':str(end_date.date()),'night_cost_total':nightcost_total,'day_spillover':spill,'night_forecast':forecast,'weekly_night_orders':{str(int(k)):int(v) for k,v in weekly_counts.items()}}
(OUT/'data'/'results.json').write_text(json.dumps(results,indent=2,default=str))
print(json.dumps(results,indent=2,default=str))




