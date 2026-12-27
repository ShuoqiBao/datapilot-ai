"""Deterministic fictional retail panel. No personal or company records."""
from pathlib import Path
import csv
import random
from math import sin, pi

ROOT=Path(__file__).resolve().parent
SAMPLE=ROOT/'data'/'retail.csv'

def make():
    r=random.Random(824)
    rows=[]
    for m in range(60):
        month=f'{2021+m//12}-{1+m%12:02d}-01'
        for i,region in enumerate(['华东','华南','华北','西南','华中']):
            for j,channel in enumerate(['线上商城','线下门店','合作渠道']):
                for k,product in enumerate(['咖啡','茶饮','烘焙','果汁']):
                    growth=1+.017*m
                    season=1+.13*sin((m-2)*pi/6)+.24*(m%12==10)+.14*(m%12==11)
                    scale=[1.45,1.12,.97,.86,.66][i]*[1.1,1,.65][j]*[1.25,1.06,.86,.7][k]
                    factor=1.55 if m==50 and j==0 else (.55 if m==59 and i==0 else 1)
                    qty=int(382*growth*season*scale*factor*r.uniform(.76,1.24))
                    revenue=round(qty*[27,22,16,19][k]*r.uniform(.91,1.04),2)
                    profit=round(revenue*(.32-j*.023-k*.021+r.uniform(-.04,.04)),2)
                    rows.append([month,region,channel,product,revenue,profit,qty])
    with SAMPLE.open('w',newline='',encoding='utf-8-sig') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['月份','区域','渠道','品类','销售额','利润','销量'])
        w.writerows(rows)

if __name__=='__main__':
    make()
