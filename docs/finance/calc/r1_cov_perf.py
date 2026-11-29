# Coverage: P(found) = 1-(1-c)^k, c = our share of active wholesalers, universe U>=830 (Hnaya claim, lower bound)
U=830
for k in (3,5,8):
    for target in (0.5,0.6,0.7):
        c=1-(1-target)**(1/k); print(f"k={k} target={target:.0%}: need {c*U:.0f} active wholesalers (c={c:.2f})")
# CAC sensitivity to hit rate (conv proportional to hit rate, ESTIMATE). 0001: CAC~3000 at 4% conv, hit 60% assumed
LTV=1610*0.96/0.15
for h in (0.6,0.45,0.3):
    cac=3000*0.6/h; print(f"hit {h:.0%}: CAC~{cac:,.0f} DA, LTV/CAC={LTV/cac:.1f}, payback={cac/(1610*0.96):.1f} mo")
print(f"LTV est={LTV:,.0f}")
# Page weight & data cost (Mobilis 1000 DA=10 GB, 2000 DA=25 GB)
for name,da,gb in (('1000/10GB',1000,10),('2000/25GB',2000,25)):
    print(name, f"{da/(gb*1024):.3f} DA/MB")
v=(600+64)*15/8/1024; print(f"15 s video 540p 600k+64k = {v:.2f} MB")
# photo search on Slow 4G (1.6 Mbps down / 0.75 up, 150 ms RTT)
up=60*8/750; down=(3*25+15)*8/1600
print(f"upload 60 KB={up:.2f}s; free results 3x25KB+15KB json={down:.2f}s; +server p95 0.8s + 3 RTT 0.45s -> {up+down+0.8+0.45:.2f}s")
down10=(10*25+20)*8/1600; print(f"paid 10 thumbs={down10:.2f}s total {up+down10+0.8+0.45:.2f}s")
session=5*(60+3*25+15)/1024 + 0.45; print(f"landing 450 KB + 5 free searches = {session:.2f} MB = {session*0.098:.2f} DA")
# R2 thumbnails storage
print(f"320px thumbs: 30k posts x1.5 img x25KB = {30000*1.5*25/1024/1024:.2f} GB/month")
