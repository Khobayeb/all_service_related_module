from odoo import models, fields, api
from odoo.tools import DEFAULT_SERVER_DATETIME_FORMAT as DATETIME_FORMAT
from io import BytesIO
from dateutil import relativedelta
import xlsxwriter
import base64
from odoo.exceptions import UserError


class CscRepairReport(models.TransientModel):
    _name = 'csc.repair.report'
    _description = 'CSC Repair Report'

    start_date = fields.Date(string='Start Date')
    end_date = fields.Date(string='End Date')
    branch_id = fields.Many2one('res.branch', domain=lambda x: [('id', 'in', x.env.user.branch_ids.ids)])
    company_id = fields.Many2one('res.company', default=lambda self:self.env.company.id)
    department_id = fields.Many2one('operating.unit', string="Department")
    datas = fields.Binary('File', readonly=True)
    datas_fname = fields.Char('Filename', readonly=True)

    def print_excel_report(self):
        data = {
            'model': self._name,
            'ids': self.ids,
            'form': {
                'start_date': self.start_date,
                'end_date': self.end_date,
                'branch_id': self.branch_id,
                'company_id': self.company_id,
                'department_id':self.department_id,
            },
        }
        start_date = data['form']['start_date']
        end_date = data['form']['end_date']
        branch_id = data['form']['branch_id']
        company_id = data['form']['company_id']
        department_id = data['form']['department_id']
        where_branch_id = "1=1"
        where_company_id = "1=1"
        where_department_id = "1=1"
        if branch_id:
            where_branch_id = " fs.so_created_branch in %s" % str(tuple(branch_id.ids)).replace(',)', ')')
        if company_id:
            where_company_id = " fs.company_id in %s" % str(tuple(company_id.ids)).replace(',)', ')')
        if department_id:
            where_department_id = " fs.departments in %s" % str(tuple(department_id.ids)).replace(',)', ')')

        query=("""
                SELECT 
                    csc_name AS csc_name,
                    string_agg(department,', ') AS departments,
                    SUM(total_repaired_qty) AS total_repaired_qty,
                    SUM(total_csc_quantity) AS total_csc_quantity,
                    ROUND(
                        CASE 
                            WHEN SUM(total_repaired_qty) = 0 THEN 0
                            ELSE (SUM(total_csc_quantity) * 100.0) / NULLIF(SUM(total_repaired_qty), 0) 
                        END, 2
                    ) AS csc_percentage,
                    SUM(total_ho_quantity) AS total_ho_quantity,
                
                    ROUND(
                        CASE 
                            WHEN SUM(total_repaired_qty) = 0 THEN 0
                            ELSE (SUM(total_ho_quantity) * 100.0) / NULLIF(SUM(total_repaired_qty), 0) 
                        END, 2
                    ) AS ho_percentage,
                    sum (inbound_softfix_repair) as inbound_softfix_repair,
                    ROUND(
                        CASE 
                            WHEN SUM(total_repaired_qty) = 0 THEN 0
                            ELSE (SUM(inbound_softfix_repair) * 100.0) / NULLIF(SUM(total_repaired_qty), 0) 
                        END, 2
                    ) AS inbound_softfix_repair_percentage,
                    sum(onsite_softfix_repair) as onsite_softfix_repair,
                    ROUND(
                        CASE 
                            WHEN SUM(total_repaired_qty) = 0 THEN 0
                            ELSE (SUM(onsite_softfix_repair) * 100.0) / NULLIF(SUM(total_repaired_qty), 0) 
                        END, 2
                    ) AS onsite_softfix_repair_percentage
                FROM (
                    SELECT 
                        br.name AS csc_name,
                        ou.name as department,
                        COUNT(drl.diagnosis_status) AS total_repaired_qty,
                        0 AS total_csc_quantity,
                        0 AS total_ho_quantity,
                        0 as onsite_softfix_repair,
                        0 as inbound_softfix_repair
                    FROM field_service fs
                    LEFT JOIN diagnosis_repair dr ON dr.order_id = fs.id
                    LEFT JOIN diagnosis_repair_lines drl ON drl.diagnosis_repair = dr.id
                    LEFT JOIN res_branch br ON br.id = fs.so_created_branch
                    LEFT JOIN operating_unit ou ON ou.id = fs.departments
                    WHERE drl.diagnosis_status = 'complete' 
                    and drl.diagnosis_date::DATE between '{}' and '{}' and {} and  {} and {}
                    GROUP BY br.id,ou.name
                
                    UNION ALL
                
                    SELECT 
                        br.name AS csc_name,
                        ou.name  as department,
                        0 AS total_repaired_qty,
                        COUNT(drl.diagnosis_status) AS total_csc_quantity,
                        0 AS total_ho_quantity,
                        0 as onsite_softfix_repair,
                        0 as inbound_softfix_repair
                    FROM field_service fs
                    LEFT JOIN diagnosis_repair dr ON dr.order_id = fs.id
                    LEFT JOIN diagnosis_repair_lines drl ON drl.diagnosis_repair = dr.id
                    LEFT JOIN res_branch br ON br.id = dr.branch_location_id
                    LEFT JOIN operating_unit ou ON ou.id = fs.departments
                    WHERE drl.diagnosis_status = 'complete' 
                      AND dr.branch_location_id = fs.so_created_branch 
                      and drl.diagnosis_date::DATE between '{}' and '{}' and {} and  {} and {}
                    GROUP BY br.id, ou.name
                
                    UNION ALL
                
                    SELECT 
                        br.name AS csc_name,
                        ou.name  as department,
                        0 AS total_repaired_qty,
                        0 AS total_csc_quantity,
                        COUNT(drl.diagnosis_status) AS total_ho_quantity,
                        0 as onsite_softfix_repair,
                        0 as inbound_softfix_repair
                    FROM field_service fs
                    LEFT JOIN diagnosis_repair dr ON dr.order_id = fs.id
                    LEFT JOIN diagnosis_repair_lines drl ON drl.diagnosis_repair = dr.id
                    LEFT JOIN res_branch br ON br.id = fs.so_created_branch
                    LEFT JOIN operating_unit ou ON ou.id = fs.departments
                    WHERE dr.branch_location_id != fs.so_created_branch 
                      AND drl.diagnosis_status = 'complete'
                      and drl.diagnosis_date::DATE between '{}' and '{}' and {} and  {} and {} 
                    GROUP BY br.id, ou.name
                    
                    UNION ALL
                
                    SELECT 
                        rb.name AS csc_name,
                        ou.name  as department,
                        0 AS total_repaired_qty,
                        0 AS total_csc_quantity,
                        0 AS total_ho_quantity,
                        count(drl.id) as onsite_softfix_repair,
                        0 as inbound_repair
                    from field_service fs
                    left join service_type st on st.id=fs.service_type
                    left join diagnosis_repair dr on dr.order_id=fs.id
                    left join diagnosis_repair_lines drl on drl.diagnosis_repair=dr.id
                    left join res_branch rb on rb.id=fs.so_created_branch
                    LEFT JOIN operating_unit ou ON ou.id = fs.departments
                    where st.name in ('Onsite') and drl.diagnosis_status = 'complete' and drl.is_part_required = false
                    and drl.diagnosis_date::DATE between '{}' and '{}' and {} and  {} and {}
                    group by st.name,rb.name, ou.name
                
                    UNION ALL
                
                    SELECT 
                        rb.name AS csc_name,
                        ou.name  as department,
                        0 AS total_repaired_qty,
                        0 AS total_csc_quantity,
                        0 AS total_ho_quantity,
                        0 as onsite_softfix_repair,
                        count(drl.id) as inbound_softfix_repair
                    from field_service fs
                    left join service_type st on st.id=fs.service_type
                    left join diagnosis_repair dr on dr.order_id=fs.id
                    left join diagnosis_repair_lines drl on drl.diagnosis_repair=dr.id
                    left join res_branch rb on rb.id=fs.so_created_branch
                    LEFT JOIN operating_unit ou ON ou.id = fs.departments
                    where st.name not in ('Onsite') and drl.diagnosis_status = 'complete' and drl.is_part_required = false
                    and drl.diagnosis_date::DATE between '{}' and '{}' and {} and  {} and {}
                    group by st.name,rb.name, ou.name
                    
                ) AS t
                               
                GROUP BY csc_name 
                HAVING csc_name IS NOT NULL"""
               .format(start_date.strftime(DATETIME_FORMAT), end_date.strftime(DATETIME_FORMAT),
                                                where_branch_id,where_company_id,where_department_id,
                                                    start_date.strftime(DATETIME_FORMAT),
                                                    end_date.strftime(DATETIME_FORMAT),
                                                    where_branch_id, where_company_id, where_department_id,
                                                    start_date.strftime(DATETIME_FORMAT),
                                                    end_date.strftime(DATETIME_FORMAT),
                                                    where_branch_id, where_company_id, where_department_id,
                                                    start_date.strftime(DATETIME_FORMAT),
                                                    end_date.strftime(DATETIME_FORMAT),
                                                    where_branch_id, where_company_id, where_department_id,
                                                    start_date.strftime(DATETIME_FORMAT),
                                                    end_date.strftime(DATETIME_FORMAT),
                                                    where_branch_id, where_company_id, where_department_id
                                                    ))

        self._cr.execute(query=query)
        result = self._cr.fetchall()
        if not result:
            raise UserError("No data found for the given date range.")
        report_name = 'CSC Repair Report'
        filename = '%s' % (report_name)
        fp = BytesIO()
        workbook = xlsxwriter.Workbook(fp)
        wbf, workbook = self.add_workbook_format(workbook=workbook)
        worksheet = workbook.add_worksheet(report_name)
        worksheet.merge_range('E1:K1', 'CSC Repair Report', wbf['header'])
        date_format = workbook.add_format({'num_format': 'yyyy-mm-dd hh:mm:ss'})
        col = 0
        row = 5
        worksheet.set_column(col, col, 5)
        worksheet.set_column(col + 1, col + 1, 30)
        worksheet.set_column(col + 2, col + 2, 30)
        worksheet.set_column(col + 3, col + 3, 25)
        worksheet.set_column(col + 4, col + 4, 25)
        worksheet.set_column(col + 5, col + 5, 10)
        worksheet.set_column(col + 6, col + 6, 25)
        worksheet.set_column(col + 7, col + 7, 10)
        worksheet.set_column(col + 8, col + 8, 25)
        worksheet.set_column(col + 9, col + 9, 10)
        worksheet.set_column(col + 10, col + 10, 25)
        worksheet.set_column(col + 11, col + 11, 10)
        worksheet.write(row, col, "SL", wbf['header_orange'])
        worksheet.write(row, col + 1, "CSC Name", wbf['header_orange'])
        worksheet.write(row, col + 2, "Departments", wbf['header_orange'])
        worksheet.write(row, col + 3, "Total Repaired Qty", wbf['header_orange'])
        worksheet.write(row, col + 4, "Repaired at CSC Qty", wbf['header_orange'])
        worksheet.write(row, col + 5, "in %", wbf['header_orange'])
        worksheet.write(row, col + 6, "Repaired at HO Qty", wbf['header_orange'])
        worksheet.write(row, col + 7, "in %", wbf['header_orange'])
        worksheet.write(row, col + 8, "Inbound Softfix Repair Qty", wbf['header_orange'])
        worksheet.write(row, col + 9, "in %", wbf['header_orange'])
        worksheet.write(row, col + 10, "Onsite Softfix Repair Qty", wbf['header_orange'])
        worksheet.write(row, col + 11, "in %", wbf['header_orange'])

        a = 1
        for value in result:
            row += 1
            worksheet.write(row, col, a)
            worksheet.write(row, col + 1, value[0])
            worksheet.write(row, col + 2, value[1])
            worksheet.write(row, col + 3, value[2])
            worksheet.write(row, col + 4, value[3])
            worksheet.write(row, col + 5, value[4])
            worksheet.write(row, col + 6, value[5])
            worksheet.write(row, col + 7, value[6])
            worksheet.write(row, col + 8, value[7])
            worksheet.write(row, col + 9, value[8])
            worksheet.write(row, col + 10, value[9])
            worksheet.write(row, col + 11, value[10])

            a = a + 1

        workbook.close()
        out = base64.encodebytes(fp.getvalue())
        self.write({'datas': out, 'datas_fname': filename})
        fp.close()
        filename += '%2Exlsx'

        return {
            'type': 'ir.actions.act_url',
            'target': 'new',
            'url': 'web/content/?model=' + self._name + '&id=' + str(
                self.id) + '&field=datas&download=true&filename=' + filename,
        }

    def add_workbook_format(self, workbook):
        colors = {
            'white_orange': '#FFFFDB',
            'orange': '#FFC300',
            'red': '#FF0000',
            'yellow': '#F6FA03',
        }

        wbf = {}
        wbf['header'] = workbook.add_format(
            {'bold': 1, 'align': 'center', 'bg_color': '#FFFFDB', 'font_color': '#000000', 'font_name': 'Georgia'})
        wbf['header'].set_border()

        wbf['header_orange'] = workbook.add_format(
            {'bold': 1, 'align': 'center', 'bg_color': colors['orange'], 'font_color': '#000000',
             'font_name': 'Georgia'})
        wbf['header_orange'].set_border()

        wbf['header_yellow'] = workbook.add_format(
            {'bold': 1, 'align': 'center', 'bg_color': colors['yellow'], 'font_color': '#000000',
             'font_name': 'Georgia'})
        wbf['header_yellow'].set_border()

        wbf['header_no'] = workbook.add_format(
            {'bold': 1, 'align': 'center', 'bg_color': '#FFFFDB', 'font_color': '#000000', 'font_name': 'Georgia'})
        wbf['header_no'].set_border()
        wbf['header_no'].set_align('vcenter')

        wbf['footer'] = workbook.add_format({'align': 'left', 'font_name': 'Georgia'})

        wbf['content_datetime'] = workbook.add_format({'num_format': 'yyyy-mm-dd hh:mm:ss', 'font_name': 'Georgia'})
        wbf['content_datetime'].set_left()
        wbf['content_datetime'].set_right()

        wbf['content_date'] = workbook.add_format({'num_format': 'yyyy-mm-dd', 'font_name': 'Georgia'})
        wbf['content_date'].set_left()
        wbf['content_date'].set_right()

        wbf['title_doc'] = workbook.add_format({
            'bold': True,
            'align': 'center',
            # 'valign': 'vcenter',
            'font_size': 11,
            'font_name': 'Georgia',
        })

        wbf['company'] = workbook.add_format({'align': 'left', 'font_name': 'Georgia'})
        wbf['company'].set_font_size(11)

        wbf['content'] = workbook.add_format()
        wbf['content'].set_left()
        wbf['content'].set_right()

        wbf['content_float'] = workbook.add_format(
            {'align': 'right', 'num_format': '#,##0.00', 'font_name': 'Georgia'})
        wbf['content_float'].set_right()
        wbf['content_float'].set_left()

        wbf['content_number'] = workbook.add_format(
            {'align': 'right', 'num_format': '#,##0', 'font_name': 'Georgia'})
        wbf['content_number'].set_right()
        wbf['content_number'].set_left()

        wbf['content_percent'] = workbook.add_format(
            {'align': 'right', 'num_format': '0.00%', 'font_name': 'Georgia'})
        wbf['content_percent'].set_right()
        wbf['content_percent'].set_left()

        wbf['total_float'] = workbook.add_format(
            {'bold': 1, 'bg_color': colors['white_orange'], 'align': 'right', 'num_format': '#,##0.00',
             'font_name': 'Georgia'})
        wbf['total_float'].set_top()
        wbf['total_float'].set_bottom()
        wbf['total_float'].set_left()
        wbf['total_float'].set_right()

        wbf['total_number'] = workbook.add_format(
            {'align': 'right', 'bg_color': colors['white_orange'], 'bold': 1, 'num_format': '#,##0',
             'font_name': 'Georgia'})
        wbf['total_number'].set_top()
        wbf['total_number'].set_bottom()
        wbf['total_number'].set_left()
        wbf['total_number'].set_right()

        wbf['total'] = workbook.add_format(
            {'bold': 1, 'bg_color': colors['white_orange'], 'align': 'center', 'font_name': 'Georgia'})
        wbf['total'].set_left()
        wbf['total'].set_right()
        wbf['total'].set_top()
        wbf['total'].set_bottom()

        wbf['total_float_yellow'] = workbook.add_format(
            {'bold': 1, 'bg_color': colors['yellow'], 'align': 'right', 'num_format': '#,##0.00',
             'font_name': 'Georgia'})
        wbf['total_float_yellow'].set_top()
        wbf['total_float_yellow'].set_bottom()
        wbf['total_float_yellow'].set_left()
        wbf['total_float_yellow'].set_right()

        wbf['total_number_yellow'] = workbook.add_format(
            {'align': 'right', 'bg_color': colors['yellow'], 'bold': 1, 'num_format': '#,##0',
             'font_name': 'Georgia'})
        wbf['total_number_yellow'].set_top()
        wbf['total_number_yellow'].set_bottom()
        wbf['total_number_yellow'].set_left()
        wbf['total_number_yellow'].set_right()

        wbf['total_yellow'] = workbook.add_format(
            {'bold': 1, 'bg_color': colors['yellow'], 'align': 'center', 'font_name': 'Georgia'})
        wbf['total_yellow'].set_left()
        wbf['total_yellow'].set_right()
        wbf['total_yellow'].set_top()
        wbf['total_yellow'].set_bottom()

        wbf['total_float_orange'] = workbook.add_format(
            {'bold': 1, 'bg_color': colors['orange'], 'align': 'right', 'num_format': '#,##0.00',
             'font_name': 'Georgia'})
        wbf['total_float_orange'].set_top()
        wbf['total_float_orange'].set_bottom()
        wbf['total_float_orange'].set_left()
        wbf['total_float_orange'].set_right()

        wbf['total_number_orange'] = workbook.add_format(
            {'align': 'right', 'bg_color': colors['orange'], 'bold': 1, 'num_format': '#,##0',
             'font_name': 'Georgia'})
        wbf['total_number_orange'].set_top()
        wbf['total_number_orange'].set_bottom()
        wbf['total_number_orange'].set_left()
        wbf['total_number_orange'].set_right()

        wbf['total_orange'] = workbook.add_format(
            {'bold': 1, 'bg_color': colors['orange'], 'align': 'center', 'font_name': 'Georgia'})
        wbf['total_orange'].set_left()
        wbf['total_orange'].set_right()
        wbf['total_orange'].set_top()
        wbf['total_orange'].set_bottom()

        wbf['header_detail_space'] = workbook.add_format({'font_name': 'Georgia'})
        wbf['header_detail_space'].set_left()
        wbf['header_detail_space'].set_right()
        wbf['header_detail_space'].set_top()
        wbf['header_detail_space'].set_bottom()

        wbf['header_detail'] = workbook.add_format({'bg_color': '#E0FFC2', 'font_name': 'Georgia'})
        wbf['header_detail'].set_left()
        wbf['header_detail'].set_right()
        wbf['header_detail'].set_top()
        wbf['header_detail'].set_bottom()

        return wbf, workbook