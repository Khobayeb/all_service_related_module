from odoo import api, fields, models, _
import datetime
from odoo.exceptions import ValidationError, UserError
from odoo.tools.float_utils import float_compare, float_is_zero, float_round
# from odoo.tools.populate import compute


class NSPRPartsTransfer(models.Model):
    _name = "nspr.parts.transfer"
    _rec_name = "picking_name"



    picking_id = fields.Many2one(
        'stock.picking',
        string="Picking ID",
        domain="[('non_serial_custom', '=', True), ('state', 'in', ['done', 'cancel'])]",
    )
    picking_name = fields.Char(string="Picking Name")


