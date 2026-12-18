import unittest
from alerts import report, DAY

class Alerts(unittest.TestCase):
    def test_delivery(self):
        t=100*DAY
        x=dict(asin='A',title='A & B',fsp=50,mrp=200,discount=75)
        def check(prior,prices):
            return report([x,x],{'A':[(t-100+i,p) for i,p in enumerate(prices)]},{'A':prior},t)[0]
        self.assertEqual(check([t-200,50],[100])['reason'],'same day')
        self.assertEqual(check([t-4*DAY,50],[])['reason'],'repeat')
        self.assertEqual(check([t-DAY,40],[])['reason'],'repeat')
        self.assertIn('Deal back',check([t-DAY,50],[100])['message'])
        self.assertEqual(check([t-200,70],[90,100,120])['usual'],100)
        self.assertEqual(check(None,[50]*3)['reason'],'not below usual')
        self.assertIn('New recorded low',check(None,[60])['message'])
        self.assertEqual(report([x,dict(x,fsp=20)],{},{},t),[])
        self.assertEqual(report([dict(x,title='Christmas')],{},{},t)[0]['reason'],'seasonal')
