# R1-05: 90-day default vs "30 first / 90 renewal" rule. All inputs are ESTIMATES unless marked (0001).
mix = {'deb':0.30,'pro':0.55,'biz':0.15}                     # (0001)
p30 = {'deb':990,'pro':1490,'biz':3900}                      # (0001)
p90 = {'deb':2590,'pro':3890,'biz':9990}                     # (0001)
P30 = sum(mix[k]*p30[k] for k in mix); P90 = sum(mix[k]*p90[k] for k in mix)
print(f"mixed price 30d={P30:.1f}  90d={P90:.1f}  90d per month={P90/3:.1f}")
arpu = 0.6*P30+0.4*P90/3
print(f"check 0001 ARPU (40% on 90d) = {arpu:.0f} DA/month")

def sim(months, new_per_month, f90_first, f90_renew, r30=0.85, r90=0.70, refund=0.05, minutes=5, conv_mult=1.0):
    # day-0 cohort model in 30-day steps; renewal prob r30 after a 30d term, r90 after a 90d term
    # refund: share of FIRST payments refunded in the 3-day guarantee (0001 alarm at 10%)
    starts = {}  # month -> list of (kind)
    cash=0; payments=[0]*months; revenue=[0]*months; active=[0]*months; refunds=0
    # queue of (month_due, n_people) for 30d and 90d payers
    import collections
    due = collections.defaultdict(float)  # month -> people renewing
    for m in range(months):
        n_new = new_per_month*conv_mult
        # first payments
        n90 = n_new*f90_first; n30 = n_new-n90
        rf90 = n90*refund; rf30 = n30*refund
        cash_m = (n90-rf90)*P90 + (n30-rf30)*P30
        payments[m] += n_new + (rf90+rf30)  # refund handled = one more manual action
        refunds += rf90*P90 + rf30*P30
        # refunded people leave
        due[m+1] += (n30-rf30)*r30
        due[m+3] += (n90-rf90)*r90
        # active count bookkeeping
        for k in range(m, min(m+1,months)): active[k]+= (n30-rf30)
        for k in range(m, min(m+3,months)): active[k]+= (n90-rf90)
        # renewals due this month
        nr = due.pop(m,0.0)
        r90n = nr*f90_renew; r30n = nr-r90n
        cash_m += r90n*P90 + r30n*P30
        payments[m] += nr
        due[m+1] += r30n*r30
        due[m+3] += r90n*r90
        for k in range(m, min(m+1,months)): active[k]+= r30n
        for k in range(m, min(m+3,months)): active[k]+= r90n
        revenue[m]=cash_m
    return dict(cash=sum(revenue), last=revenue[-1], pay=payments, active=active, refunds=refunds,
                hours_last=payments[-1]*minutes/60, payers_new=new_per_month*conv_mult)

NEW=40   # 1000 sign-ups/month x 4% free->paid (0001 daily-limit scenario)
base = dict(new_per_month=NEW)
A = sim(12, NEW, 0.40, 0.40)
B = sim(12, NEW, 0.15, 0.50)
C = sim(12, NEW, 0.15, 0.15)
for name,s in [('A 90 default always (0001)',A),('B 30 first / 90 renewal',B),('C 30 default always',C)]:
    print(f"{name:30s} 12-mo cash={s['cash']:>10,.0f}  m12 cash={s['last']:>8,.0f}  active m12={s['active'][-1]:6.1f}  payments m12={s['pay'][-1]:5.1f}  hours m12={s['hours_last']:4.1f}  refunds 12mo={s['refunds']:>7,.0f}")
# 6-month view (Gate 3 / review 2027-04-15 horizon)
for name,(f1,fr) in [('A',(0.40,0.40)),('B',(0.15,0.50)),('C',(0.15,0.15))]:
    s=sim(6,NEW,f1,fr); print(f"6-mo {name}: cash={s['cash']:,.0f} active m6={s['active'][-1]:.1f} hours m6={s['hours_last']:.1f}")

# break-even conversion uplift for B vs A on 12-month cash, and on 6-month cash
def be(months, f1, fr, r90=0.70):
    a = sim(months,NEW,0.40,0.40,r90=r90)['cash']
    lo,hi=0.5,2.0
    for _ in range(60):
        mid=(lo+hi)/2
        if sim(months,NEW,f1,fr,conv_mult=mid,r90=r90)['cash']<a: lo=mid
        else: hi=mid
    return hi-1
for r90 in (0.614,0.70,0.80):
    print(f"r90={r90}: B needs +{be(12,0.15,0.50,r90)*100:.1f}% first-payment conversion to match A on 12-mo cash; +{be(6,0.15,0.50,r90)*100:.1f}% on 6-mo")

# first-payment risk and cash on the first payment only
for f1 in (0.40,0.15):
    avg_first = (1-f1)*P30 + f1*P90
    print(f"f90_first={f1}: avg first ticket={avg_first:,.0f} DA ; refund exposure per refunded first payer={avg_first:,.0f}")
CAC=3000
print(f"CAC {CAC}: first ticket 30d covers {P30/CAC*100:.0f}% of CAC, 90d covers {P90/CAC*100:.0f}%")

# hours at 300 subscribers steady state (0001 method: 5 min/payment)
for share in (0.40,0.15,0.50*0.85+0.15*0.15):  # B steady ~ mostly renewers
    pay=300*((1-share)+share/3); print(f"300 subs, {share:.0%} on 90d: {pay:.0f} payments/month = {pay*5/60:.1f} h/month")
# subscribers where manual checks hit 10 h/week (0001 alarm)
for share in (0.40,0.15,0.44):
    per_sub=((1-share)+share/3)*5/60*12/52  # hours per week per sub
    print(f"{share:.0%} on 90d: 10 h/week reached at {10/per_sub:.0f} subscribers")
