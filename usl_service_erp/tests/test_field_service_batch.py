from faker import Faker
from datetime import date

faker = Faker()
service_type = env['service.type'].create({'name': faker.word()})
def today():
    return date.today()

# Get or create required related records
partner = env['res.partner'].search([], limit=1)
if not partner:
    partner = env['res.partner'].create({'name': faker.company(), 'mobile': faker.phone_number()})

product = env['product.product'].search([], limit=1)
if not product:
    product = env['product.product'].create({
        'name': faker.word(),
        'uom_id': env.ref('uom.product_uom_unit').id,
        'uom_po_id': env.ref('uom.product_uom_unit').id,
        'type': 'consu',
        'warranty': 12,
    })

service_type = env['service.type'].search([], limit=1)
if not service_type:
    service_type = env['service.type'].create({'name': faker.word()})

warranty_status = env['warranty.status'].search([], limit=1)
if not warranty_status:
    warranty_status = env['warranty.status'].create({'name': 'Warranty', 'is_warranty': True})

operating_unit = env['operating.unit'].search([], limit=1)
if not operating_unit:
    operating_unit = env['operating.unit'].create({'name': faker.word()})

symptom_type = env['symptoms.type'].search([], limit=1)
if not symptom_type:
    symptom_type = env['symptoms.type'].create({'name': faker.word()})

origin_department = env['operating.unit'].search([], limit=1)
if not origin_department:
    origin_department = env['operating.unit'].create({'name': faker.word()})

communication_media = env['communication.media'].search([], limit=1)
if not communication_media:
    communication_media = env['communication.media'].create({'name': faker.word()})

for _ in range(10):  # Create 10 records
    vals = {
        'retail': partner.id,
        'customer_id': partner.id,
        'branch_name': 1,
        'product_id': product.id,
        'imei_no': faker.unique.ean13(),
        'service_type': service_type.id,
        'departments': operating_unit.id,
        'origin_department': origin_department.id,
        'communication_media': communication_media.id,
        'p_date': today(),
        'p_delivery_date': today(),
        'severity': 'general',
        'warranty_status': warranty_status.id,
        'order_date': faker.date_time_this_year(),
        'remark': faker.text(),
        'symptoms_lines_ids': [(0, 0, {
            'symptoms': symptom_type.id
        })],
    }
    env['field.service'].create(vals)

print("10 fake field.service records created!")