# your_module/tests/test_service_type.py

from odoo.tests.common import TransactionCase
from faker import Faker

class TestServiceType(TransactionCase):

    def setUp(self):
        super().setUp()
        self.faker = Faker()

    def test_create_service_type(self):
        service_type = self.env['service.type'].create({
            'name': self.faker.word()
        })
        self.assertTrue(service_type.name)
        self.assertIn(service_type._name, ['service.type'])
