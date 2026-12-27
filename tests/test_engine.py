"""Run with python -m unittest discover -s tests -v. No downloads required."""
import unittest
import csv,io,json
from unittest.mock import patch
import openpyxl
from benchmark import demo,ROOT,CASES,TRANSFER,TRANSFER_FILE,FILE
from planner import plan
from analysis_engine import analyze,load_table,forecast,live_check

class EngineTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.df,cls.i=demo()

    def ask(self,q):
        return analyze(self.df,self.i,plan(q,self.i,'rules'))

    def test_totals_without_sql_or_pandas_oracle(self):
        with (ROOT/'data'/'retail.csv').open(encoding='utf-8-sig') as f:
            rows=list(csv.DictReader(f))
        self.assertEqual(sum(int(r['销量']) for r in rows),self.ask('销量合计')['y'][0])
        self.assertAlmostEqual(sum(float(r['利润']) for r in rows)/len(rows),self.ask('利润平均')['y'][0])
        self.assertEqual(self.i['rows'],3600)

    def test_dimension_filter(self):
        result=self.ask('华东销售额合计')
        self.assertEqual(result['args'],['华东'])
        self.assertNotIn('华东',result['sql'])
        self.assertAlmostEqual(result['y'][0],11524374.55,places=2)

    def test_change(self):
        r=self.ask('按区域拆解销售额环比变动')
        self.assertAlmostEqual(sum(r['y']),729667.95-980788.35,places=2)
        self.assertEqual(r['labels'][0],'华东')

    def test_follow_up(self):
        p=plan('按区域比较销售额排名',self.i,'rules')
        f=plan('换成利润呢',self.i,'rules',p)
        self.assertEqual((f['dim'],f['metric'],f['op']),('区域','利润','rank'))

    def test_reject(self):
        for q in ['销售额同比','删除销量','2024年的销售额合计','利润率总和','预测未来8个月销售额']:
            self.assertEqual(self.ask(q)['plan']['op'],'reject',q)

    def test_live_statistic_guard(self):
        for q in ['用电量的标准差是多少','standard deviation of sales','销量的方差']:
            denied=live_check(q,dict(op='total'))
            self.assertEqual(denied['op'],'reject')
            self.assertNotIn('sql',analyze(self.df,self.i,denied))

    def test_forecast_context(self):
        prior={'op':'forecast','horizon':5}
        self.assertEqual(live_check('换成销量呢',{'op':'forecast','horizon':3},prior)['horizon'],5)

    def test_quality(self):
        df,i=load_table('date,amount,store\n2024-01,1,east\n2024-01,1,east\n2024-03,,west'.encode(),'a.csv')
        self.assertEqual((i['duplicates'],i['missing']),(1,1))
        self.assertEqual(analyze(df,i,plan('检查数据质量',i,'rules'))['y'],[0,1,0])

    def test_excel(self):
        wb=openpyxl.Workbook()
        wb.active.append(['商店','金额'])
        wb.active.append(['东店',10])
        wb.active.append(['西店',20])
        raw=io.BytesIO()
        wb.save(raw)
        df,i=load_table(raw.getvalue(),'example.xlsx')
        self.assertEqual(analyze(df,i,plan('按商店比较金额',i,'rules'))['y'],[20.,10.])

    def test_bad_inputs(self):
        for raw in [b'',b'a,a\n1,2',b'A,a\n1,2',b'a,b\n1,2,3']:
            with self.assertRaises(ValueError):load_table(raw,'bad.csv')

    def test_quoting(self):
        df,i=load_table(b'"sales""amount",loc\n2,south\n3,north','quotes.csv')
        r=analyze(df,i,plan('sum sales"amount',i,'rules'))
        self.assertEqual(r['y'],[5.])
        self.assertIn('"sales""amount"',r['sql'])

    def test_numerical_mismatch_stops_output(self):
        with patch('pandas.Series.sum',return_value=0):
            with self.assertRaisesRegex(ValueError,'不一致'):
                self.ask('销量合计')

    def test_out_of_time(self):
        r=self.ask('销售额趋势')
        y=r['y'].copy()
        a=forecast(r['labels'],y,3)
        y[-1]*=5
        b=forecast(r['labels'],y,3)
        self.assertEqual(a['scores'],b['scores'])
        self.assertEqual(a['holdout'],b['holdout'])
        self.assertNotEqual(a['test'],b['test'])
        self.assertEqual(a['dates'],['2026-01','2026-02','2026-03'])
        self.assertEqual(a['origins'],8)

    def test_gaps(self):
        r=self.ask('销售额趋势')
        with self.assertRaisesRegex(ValueError,'不连续'):
            forecast(r['labels'][:4]+r['labels'][5:],r['y'][:4]+r['y'][5:],3)

    def test_results_match_question_sets(self):
        for file,cases in [(FILE,CASES),(TRANSFER_FILE,TRANSFER)]:
            b=json.loads(file.read_text(encoding='utf8'))
            self.assertEqual(len(b['groups']),3)
            for g in b['groups']:
                self.assertEqual([(r['q'],r['target']) for r in g['rows']],cases)
                self.assertEqual(g['correct'],sum(r['target']==r['got'] for r in g['rows']))
                if g['mode']!='rules':self.assertGreater(g['tokens'],0)
