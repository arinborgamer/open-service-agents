import unittest
from open_service_agents import collaboration, payments, projects
from tests import test_workflows, test_collaboration


class RevenueShareTests(unittest.TestCase):
    setUp=test_workflows.Workflows.setUp
    ready=test_workflows.Workflows.ready
    event=test_workflows.Workflows.event
    payload=test_workflows.Workflows.payload

    def test_default_sale_allocates_sixty_to_creator_and_forty_to_business(self):
        jid=self.ready();payments.approve_product(self.store,jid,'split-default',9900)
        order=payments.checkout(self.store,'split-default','buyer@example.com','demo')
        with self.store.connect() as db:
            db.execute('INSERT INTO order_affiliates VALUES(?,?)',(order['id'],'creator_code'))
        self.event(self.payload(order))
        totals=payments.ledger(self.store)['totals'][0]
        self.assertEqual(totals['gross_minor'],9900)
        self.assertEqual(totals['accrued_partner_share_minor'],5940)
        self.assertEqual(totals['accrued_business_share_minor'],3960)
        self.event(self.payload(order))
        self.assertEqual(payments.ledger(self.store)['totals'][0],totals)

    def test_unattributed_sale_does_not_claim_creator_commission(self):
        jid=self.ready();payments.approve_product(self.store,jid,'unattributed',9900)
        order=payments.checkout(self.store,'unattributed','buyer@example.com','demo')
        self.event(self.payload(order))
        row=payments.ledger(self.store)['totals'][0]
        self.assertEqual(row['accrued_partner_share_minor'],0)
        self.assertEqual(row['accrued_business_share_minor'],9900)

    def test_invalid_percentage_types_do_not_enter_payment_configuration(self):
        jid=self.ready()
        for value in (True,False,6000.1,'6000',-1,10001):
            with self.assertRaises(ValueError):payments.approve_product(self.store,jid,'bad-share',9900,partner_bps=value)

    def test_explicit_historical_share_and_rounding_are_preserved(self):
        jid=self.ready();payments.approve_product(self.store,jid,'legacy-share',9900,partner_bps=3000)
        with self.store.connect() as db:
            self.assertEqual(db.execute('SELECT partner_bps FROM products WHERE id=?',('legacy-share',)).fetchone()[0],3000)
            db.execute('INSERT INTO ledger VALUES(?,?,?,?,?,?)',('rounding-payment','rounding-order',101,60,'USD','demo'))
        total=payments.ledger(self.store)['totals'][0]
        self.assertEqual(total['accrued_business_share_minor'],41)
        self.assertEqual(total['gross_minor'],total['accrued_partner_share_minor']+total['accrued_business_share_minor'])


class CollaborationShareTests(unittest.TestCase):
    setUp=test_collaboration.CollaborationTests.setUp
    ready=test_collaboration.CollaborationTests.ready

    def test_collaboration_terms_carry_into_approval_and_reject_mismatched_override(self):
        self.assertEqual(self.p['creator_share_bps'],6000)
        snap,jid=self.ready()
        collaboration.approve(self.store,self.p['id'],{'version':snap['version'],'job_id':jid,
            'digest':snap['draft']['digest'],'note':'Approved test fixture.'})
        terms=payments.revenue_split(self.store,jid)
        self.assertEqual((terms['creator_bps'],terms['business_bps']),(6000,4000))
        self.assertFalse(terms['automatic_payouts'])
        self.assertIn('eligible', terms['provider_credit'])
        with self.assertRaisesRegex(ValueError,'differs'):payments.approve_product(self.store,jid,'wrong-split',9900,partner_bps=0)
        payments.approve_product(self.store,jid,'right-split',9900)
        with self.store.connect() as db:
            self.assertEqual(db.execute('SELECT partner_bps FROM products WHERE id=?',('right-split',)).fetchone()[0],6000)

    def test_omitted_share_on_update_does_not_rewrite_existing_agreement(self):
        p=projects.save(self.store,{**self.p,'creator_share_bps':5500})
        data={k:v for k,v in p.items() if k!='creator_share_bps'}
        updated=projects.save(self.store,{**data,'next_action':'Keep this agreement'})
        self.assertEqual(updated['creator_share_bps'],5500)
