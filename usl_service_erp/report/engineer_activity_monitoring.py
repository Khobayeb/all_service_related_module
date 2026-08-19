from odoo import api, fields, models, _
from datetime import date
from datetime import datetime
from odoo.exceptions import ValidationError
from odoo.tools import DEFAULT_SERVER_DATE_FORMAT as DATE_FORMAT
from odoo.tools import DEFAULT_SERVER_DATETIME_FORMAT as DATETIME_FORMAT
from io import BytesIO
from dateutil import relativedelta
from datetime import datetime
import xlsxwriter
import base64


class EngineerActivityMonitoring(models.Model):
    _name = "engineer.activity.monitoring"
    _description = "Engineer Activity Monitoring "

    from_date = fields.Date(string="From Date", required=True, default=fields.Date.today)
    to_date = fields.Date(string="To Date", required=True, default=fields.Date.today)
    branch_id = fields.Many2one("res.branch", string="Branch")
    project = fields.Many2one("field.service.department", string="Project")
    warranty_status = fields.Many2one("warranty.status", string="Warranty Status")
    status = fields.Many2one("repair.status", string="Status")
    item = fields.Many2one("product.product", string="Item")
    engineer = fields.Many2one("res.users", string="Engineer")
    engineer_activity_monitor_ids = fields.One2many("engineer.activity.monitoring.lines", 'eng_activity_id',
                                                    string="Engineer Activity")

    @api.onchange('from_date', 'to_date', 'project', 'branch_id', 'status', 'warranty_status', 'item', 'engineer')
    def _onchange_invoice_monitor(self):
        if not self.from_date and not self.to_date and not self.branch_id and not self.status \
                and not self.warranty_status and not self.item and not self.engineer:
            self.engineer_activity_monitor_ids = [(5, 0, 0)]
        else:
            data = {
                'model': self._name,
                'ids': self.ids,
                'form': {
                    'from_date': self.from_date,
                    'to_date': self.to_date,
                    'branch_id': self.branch_id,
                    'project': self.project,
                    'status': self.status,
                    'warranty_status': self.warranty_status,
                    'item': self.item,
                    'engineer': self.engineer,
                },
            }
            from_date = data['form']['from_date']
            to_date = data['form']['to_date']
            branch_id = data['form']['branch_id']
            project = data['form']['project']
            status = data['form']['status']
            warranty_status = data['form']['warranty_status']
            item = data['form']['item']
            engineer = data['form']['engineer']

            where_branch_id = "1=1"
            where_project = "1=1"
            where_status = "1=1"
            where_warranty_status = "1=1"
            where_item = "1=1"
            where_engineer = "1=1"

            if not from_date:
                from_date = '2023-01-25'
            if not to_date:
                to_date = datetime.now()

            if branch_id:
                where_branch_id = " fs.branch_name = %s" % branch_id.id
            if project:
                where_project = " fs.departments = %s" % project.id
            if item:
                where_item = " fs.product_id = %s" % item.id
            if status:
                where_status = " ael.assign_status2 = %s" % status.id
            if warranty_status:
                where_warranty_status = " fs.warranty_status = %s" % warranty_status.id
            if engineer:
                where_engineer = " ael.engineer_name = %s" % engineer.id

            query = """select fs.id,fs.product_id,fs.departments,fs.order_date,aed.create_uid,ael.engineer_name, 
                    ael.assign_date,ael.assign_status2,ael.delivery_date,fs.warranty_status,fs.branch_name
                    from field_service fs 
                    left join assign_engineer_details aed on fs.id = aed.order_id
                    left join assign_engineer_lines ael on aed.id = ael.engineer_id
                    left join res_users ru on ru.id = ael.engineer_name 
                    left join res_partner rp on rp.id=ru.partner_id
                    left join product_product pp ON (pp.id =fs.product_id )
                    LEFT JOIN product_template pt ON (pt.id = pp.product_tmpl_id)
                    left join res_branch rb on( rb.id = fs.branch_name)
                    left join field_service_department fsd on fsd.id = fs.departments
                    left join res_users aru on (aru.id = ael.create_uid )
                    left join res_partner arp on (arp.id=aru.partner_id)
                    left join warranty_status ws on (ws.id = fs.warranty_status)
                    left join repair_status as rs on (rs.id =ael.assign_status2)
                    where  ael.create_date between '{}' and '{}' and {} and {} and {} and {} and {} and {} """.format(
                    from_date.strftime(DATETIME_FORMAT),
                    to_date.strftime(DATETIME_FORMAT),
                    where_branch_id,
                    where_project,
                    where_item,
                    where_status,
                    where_warranty_status,
                    where_engineer,
            )
            self._cr.execute(query=query)
            results = self._cr.fetchall()
            activity_lists = [(5, 0, 0)]
            self.engineer_activity_monitor_ids = [(5, 0, 0)]
            for result in results:
                activity_lists.append((0, 0, {
                    'so_order_no': result[0],
                    'product_id': result[1],
                    'service_department_id': result[2],
                    'so_order_date': result[3],
                    'assigned_by': result[4],
                    'engineer_id': result[5],
                    'assigned_date': result[6],
                    'status': result[7],
                    'delivery_date': result[8],
                    'warranty_status': result[9],
                    'branch': result[10],
                }))
            self.engineer_activity_monitor_ids = activity_lists

    # def _onchange_engineer_activity_monitor(self):
    #     for rec in self:
    #
    #         monitor_activity_id = rec.env['assign.engineer.lines'].search(['|', '|', '|',
    #                                                                        ('create_date', '>=', rec.from_date),
    #                                                                        ('create_date', '<=', rec.to_date),
    #                                                                        ('engineer_name', '=', rec.engineer.id),
    #                                                                        ('assign_status2', '=', rec.status.id),
    #                                                                        ])
    #
    #         monitor_list = [(5, 0, 0)]
    #         rec.engineer_activity_monitor_ids = [(5, 0, 0)]
    #         for monitoring in monitor_activity_id:
    #             monitor_list.append((0, 0, {
    #                 'so_order_no': monitoring.engineer_id.order_id,
    #                 'product_id': monitoring.engineer_id.item.id,
    #                 'service_department_id': monitoring.create_uid.service_department_id.id,
    #                 'assigned_by': monitoring.create_uid.id,
    #                 'engineer_id': monitoring.engineer_name.id,
    #                 'so_order_date': monitoring.engineer_id.order_id.order_date,
    #                 'assigned_date': monitoring.assign_date,
    #                 'status': monitoring.assign_status2.id,
    #                 'delivery_date': monitoring.delivery_date,
    #                 'warranty_status': monitoring.engineer_id.order_id.warranty_status.id,
    #                 'branch': monitoring.create_uid.branch_id.id,
    #             }))
    #         rec.engineer_activity_monitor_ids = monitor_list


class EngineerActivityMonitoringLines(models.Model):
    _name = "engineer.activity.monitoring.lines"
    _description = "Engineer Activity Monitoring Lines"

    eng_activity_id = fields.Many2one('engineer.activity.monitoring', string='Engineer Activity')
    so_order_no = fields.Many2one('field.service', string='Service order No')
    product_id = fields.Many2one('product.product', string='Product')
    service_department_id = fields.Many2one("field.service.department", string="Department")
    so_order_date = fields.Date(string='Service Order Date')
    assigned_by = fields.Many2one('res.users', string="Assigned By")
    engineer_id = fields.Many2one('res.users', string="Engineer")
    assigned_date = fields.Date(string="Assigned Date")
    status = fields.Many2one("repair.status", string="Status")
    delivery_date = fields.Date(string="Delivery Date")
    warranty_status = fields.Many2one('warranty.status', string="Warranty Status")
    branch = fields.Many2one("res.branch", string="Branch")
