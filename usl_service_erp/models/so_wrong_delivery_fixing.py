from odoo import api, fields, models, _
from odoo.exceptions import ValidationError, UserError
from odoo.tests import result
class InheritStockMove(models.Model):
    _inherit = "stock.move"

    def _trigger_assign(self):
        if self:
            for record in self:
                if (record.state=='done' and record.picking_id.custom_operation_receive and record.so_reference) or record.picking_id.is_requisition or record.picking_id.picking_custom:
                    return
                else:
                    return super(InheritStockMove,self)._trigger_assign()
        else:
            return super(InheritStockMove, self)._trigger_assign()





class InheritStockPicking(models.Model):
    _inherit = "stock.picking"

    # def action_confirm(self):
    #     for record in self:
    #         if record.name.startswith('SOT'):
    #             query="""select sm.id from stock_move sm
    #                      left join stock_lot on sm.serial_no = stock_lot.name where sm.picking_id={}""".format(record.id)
    #             self._cr.execute(query=query)
    #             get_defective_serial_move=[move[0] for move in self._cr.fetchall()]
    #             get_move=record.move_ids_without_package.fildered(lambda x:x.id in get_defective_serial_move)
    #             for move in get_move:
    #                 move.clear_all_line()
    #                 get_correct_serial=self.env['stock.lot'].sudo().search([('name', '=', move.serial_no),('ref','!=','defective serial no')])
    #                 move.lot_ids=[(5,0,0)]
    #                 move.lot_ids=[(6, 0, get_correct_serial.ids)]
    #         return super(InheritStockPicking, self).action_confirm()

    def action_confirm(self):
        for record in self:
            #When deliver SO check it added in any undone picking
            for line in record.move_ids_without_package:
                so_ref = line.so_reference or line.order_id
                if record.name.startswith("SOD"):
                    check_so_has_any_transfer_pending = self.env['stock.move'].sudo().search(
                        [('order_id', '=', so_ref.id), ('state', 'not in', ('done', 'cancel'))])
                    for undone_picking in check_so_has_any_transfer_pending:
                        undone_picking.picking_id.service_order_id=[(3,so_ref.id)]
                        values = undone_picking.picking_id._prepare_lines_from_services(undone_picking.picking_id.service_order_id)
                        undone_picking.picking_id.addons_ids = values.get('addons_ids', [(5, 0, 0)])
                        undone_picking.picking_id.item_consumption_ids = values.get('item_consumption_ids', [(5, 0, 0)])
                        undone_picking.picking_id.move_ids_without_package = values.get('move_ids_without_package', [(5, 0, 0)])
                        undone_picking.picking_id.special_notes_ids = values.get('special_notes_ids', [(5, 0, 0)])
            #When deliver SO check it added in any undone picking
            so_delivery_fixing = self.env['so.wrong.delivery.fixing']
            for line in record.move_ids_without_package:
                # if line.picking_id.custom_operation_receive and line.default_serial_numbers and line.
                if (line.so_reference or line.order_id) and not line.picking_id.custom_operation_receive and line.product_id.product_tmpl_id.tracking == 'serial':
                    lot_name = line.imei_no or line.serial_no
                    lot_id = self.env['stock.lot'].sudo().search(
                        [('name', '=', lot_name), ('ref', '!=', 'defective serial no')])
                    if lot_id:
                        # if lot_id==66682:
                        #     print("Hello")
                        so_delivery_fixing.apply_from_picking(lot_id)
                    else:
                        # if line.order_id.service_type.is_onsite == True:
                        #     continue
                        # else:
                        raise ValidationError(_("Something wrong with serial no:{}\nProduct:{}".format(lot_name, line.product_id.name)))
            if record.name.startswith('SOT'):
                query="""select sml.move_id from stock_move_line sml
                         left join stock_lot sl on sml.lot_id = sl.id where sml.picking_id={} and sl.ref='defective serial no'""".format(record.id)
                self._cr.execute(query=query)
                get_defective_serial_move=[move[0] for move in self._cr.fetchall()]
                get_move=record.move_ids_without_package.filtered(lambda x:x.id in get_defective_serial_move)
                for move in get_move:
                    move.clear_all_line()
                    get_correct_serial=self.env['stock.lot'].sudo().search([('name', '=', move.serial_no),('ref','!=','defective serial no')])
                    move.lot_ids=[(5,0,0)]
                    move.lot_ids=[(6, 0, get_correct_serial.ids)]
            return super(InheritStockPicking, self).action_confirm()

    def action_assign(self):
        for record in self:
            so_delivery_fixing = self.env['so.wrong.delivery.fixing']
            for line in record.move_ids_without_package:
                if (line.so_reference or line.order_id) and not line.picking_id.custom_operation_receive  and line.product_id.product_tmpl_id.tracking == 'serial':
                    lot_name = line.imei_no or line.serial_no
                    lot_id = self.env['stock.lot'].sudo().search(
                        [('name', '=', lot_name), ('ref', '!=', 'defective serial no')])
                    if lot_id:
                        so_delivery_fixing.apply_from_picking(lot_id)
                    else:
                        # if line.order_id.service_type.is_onsite == True:
                        #     continue
                        # else :
                        raise ValidationError(_("Something wrong with serial no:{}\nProduct:{}".format(lot_name, line.product_id.name)))
                    line.clear_all_line()
            return super(InheritStockPicking, self).action_assign()

    def button_validate(self):
        for record in self:
            so_delivery_fixing=self.env['so.wrong.delivery.fixing']
            for line in record.move_ids_without_package:
                if (line.so_reference or line.order_id) and not line.picking_id.custom_operation_receive  and line.product_id.product_tmpl_id.tracking == 'serial':
                    so_ref= line.so_reference or line.order_id
                    lot_name=line.imei_no or line.serial_no
                    lot_id = self.env['stock.lot'].sudo().search([('name', '=', lot_name),('ref','!=','defective serial no')])
                    if lot_id:
                        so_delivery_fixing.apply_from_picking(lot_id)
                    else:
                        # if line.order_id.service_type.is_onsite == True:
                        #     continue
                        # else:
                        raise ValidationError(_("Something wrong with serial no:{}\nProduct:{}".format(lot_name,line.product_id.name)))

                    origin=record.origin or ''
                    if record.name.startswith("SOD") and not origin.startswith('Return of SOD'):
                        #check SO status for delivery
                        get_all_delivery_state_repair_status=self.env['repair.status'].sudo().search([('is_delivery','=',True)])
                        # if so_ref.repair_status1.transection_type.name not in ('Ready To Deliver','Product Return To Customer'):
                        if so_ref.repair_status1.id not in get_all_delivery_state_repair_status.ids:
                            raise ValidationError(_("{} already delivered.".format(so_ref.order_no)))
                        #check SO status for delivery
                        # When deliver SO check it added in any undone picking
                        check_so_has_any_transfer_pending = self.env['stock.move'].sudo().search(
                            [('order_id', '=', so_ref.id), ('state', 'not in', ('done', 'cancel'))])
                        for undone_picking in check_so_has_any_transfer_pending:
                            undone_picking.picking_id.service_order_id = [(3, so_ref.id)]
                            values = undone_picking.picking_id._prepare_lines_from_services(
                                undone_picking.picking_id.service_order_id)
                            undone_picking.picking_id.addons_ids = values.get('addons_ids', [(5, 0, 0)])
                            undone_picking.picking_id.item_consumption_ids = values.get('item_consumption_ids',
                                                                                        [(5, 0, 0)])
                            undone_picking.picking_id.move_ids_without_package = values.get('move_ids_without_package',
                                                                                            [(5, 0, 0)])
                            undone_picking.picking_id.special_notes_ids = values.get('special_notes_ids', [(5, 0, 0)])

                        # check_so_has_any_transfer_pending= self.env['stock.move'].sudo().search([('order_id','=',so_ref.id),('state','not in',('done','cancel'))],limit=1)
                        # if check_so_has_any_transfer_pending:
                        #     raise ValidationError(_("Service order: '{}' already added in '{}'\nYou can not deliver it.").format(line.so_reference.order_no,check_so_has_any_transfer_pending.picking_id.name))
                        # When deliver SO check it added in any undone picking
            return super(InheritStockPicking,self).button_validate()

class SoWrongDeliveryFixing(models.Model):
    _name = 'so.wrong.delivery.fixing'
    _description = 'SO Wrong Delivery Fixing'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    state = fields.Selection([
        ('draft', 'Draft'),
        ('apply', 'Apply'),
    ], string='Status', default='draft', tracking=True)

    domain_lot_ids = fields.Many2many(
        'stock.lot',
        string='Lot Domain',
        compute='_compute_lot_domain',
        store=False
    )

    lot_ids = fields.Many2many(
        'stock.lot',
        string='Lot/Serial Numbers',
        domain="[('id', 'in', domain_lot_ids)]",
        tracking=True
    )

    @api.depends('state')
    def _compute_lot_domain(self):
        self.env.cr.execute("""
            SELECT DISTINCT sl.id
            FROM stock_move sm
            LEFT JOIN stock_move_line sml ON sml.move_id = sm.id
            LEFT JOIN stock_lot sl ON sl.id = sml.lot_id
            WHERE sm.state = 'done'
              AND sm.product_uom_qty < sm.quantity
              AND sm.reference ILIKE 'SOD%%'
              AND sl.id IS NOT NULL
              AND sl.name NOT IN (
                  SELECT serial FROM (
                      SELECT imei_no AS serial FROM stock_move
                      WHERE state = 'done' AND product_uom_qty < quantity AND reference ILIKE 'SOD%%' AND imei_no IS NOT NULL
                      UNION ALL
                      SELECT serial_no AS serial FROM stock_move
                      WHERE state = 'done' AND product_uom_qty < quantity AND reference ILIKE 'SOD%%' AND serial_no IS NOT NULL
                  ) AS t
              )
        """)

        lot_ids = [row[0] for row in self.env.cr.fetchall()]

        lots = self.env['stock.lot'].browse(lot_ids)

        for record in self:
            record.domain_lot_ids = lots

    @api.model
    def _get_sod_moves(self,lot):
        """Return recordset of done SOD stock moves where product_uom_qty < quantity."""
        query="""
            SELECT sm.id FROM stock_move sm
            left join stock_move_line sml on sml.move_id=sm.id
            WHERE sm.state = 'done'
              AND sm.product_uom_qty < sm.quantity
              AND sm.reference ILIKE 'SOD%'
              AND sml.lot_id={}
        """.format(lot.id)
        self.env.cr.execute(query=query)
        move_ids = [row[0] for row in self.env.cr.fetchall()]
        return self.env['stock.move'].browse(move_ids)

    def apply_from_picking(self,lot_ids):
        for lot in lot_ids:
            sod_moves = self._get_sod_moves(lot)
            self._process_lot_fix(lot, sod_moves)
        return True


    def action_apply(self):
        """Apply the wrong delivery fix for each selected lot/serial."""
        self.ensure_one()
        if not self.lot_ids:
            raise UserError("Please select at least one Lot/Serial Number.")



        for lot in self.lot_ids:
            sod_moves = self._get_sod_moves(lot)
            self._process_lot_fix(lot, sod_moves)

        self.state = 'apply'

        # # Return lot domain again
        # self.env.cr.execute("""
        #             SELECT sl.name FROM stock_move sm
        #             LEFT JOIN stock_move_line sml ON sml.move_id = sm.id
        #             LEFT JOIN stock_lot sl ON sl.id = sml.lot_id
        #             WHERE sm.state = 'done'
        #               AND sm.product_uom_qty < sm.quantity
        #               AND sm.reference ILIKE 'SOD%%'
        #               AND sl.name NOT IN (
        #                   SELECT serial FROM (
        #                       SELECT imei_no AS serial FROM stock_move
        #                       WHERE state = 'done' AND product_uom_qty < quantity AND reference ILIKE 'SOD%%' AND imei_no IS NOT NULL
        #                       UNION ALL
        #                       SELECT serial_no AS serial FROM stock_move
        #                       WHERE state = 'done' AND product_uom_qty < quantity AND reference ILIKE 'SOD%%' AND serial_no IS NOT NULL
        #                   ) AS t
        #               )
        #         """)
        # lot_names = [row[0] for row in self.env.cr.fetchall() if row[0]]
        # return {'domain':{'lot_ids':[('name', 'in', lot_names)]}}
        # Return lot domain again
        return True

    def _process_lot_fix(self, lot, sod_moves):
        """
        Process the fix for a single lot/serial.

        Scenario 1: lot delivered by correct SO (self.service_order_id) AND also by wrong SO
            -> Delete the wrong delivery stock.move.line (only if that delivery is NOT related to the correct SO)

        Scenario 2: lot delivered ONLY by wrong SO (not by correct SO)
            -> Delete the wrong delivery stock.move.line
            -> Find the last transfer and insert a stock.quant record
        """
        # Get move lines for this lot from SOD moves
        wrong_move_lines = self.env['stock.move.line']
        for move in sod_moves:
            lines = move.move_line_ids.filtered(lambda l: l.lot_id == lot)
            wrong_move_lines |= lines

        if not wrong_move_lines:
            # raise UserError(
            #     f"No wrong delivery stock move lines found for lot/serial '{lot.name}'."
            # )
            return
        # get_lot=self.env['stock.lot'].sudo().search([('id','=',lot)])
        related_so=self.env['field.service'].sudo().search([('imei_no','=',lot.name)])
        # Check if the lot is already delivered by the correct service order
        correct_so_delivered = self._check_lot_delivered_by_correct_so(lot, sod_moves,related_so)

        if correct_so_delivered:
            # Scenario 1: Lot already delivered by correct SO
            # Delete wrong delivery lines only if the wrong delivery is NOT related to the correct SO
            for move_line in wrong_move_lines:
                # wrong_picking = move_line.picking_id
                # Check if this wrong delivery picking is related to the correct SO
                # is_correct_so_related = (
                #     wrong_picking.service_order_id == self.service_order_id
                #     or self.service_order_id in wrong_picking.service_ids
                # )
                # if not is_correct_so_related:
                # move_line.unlink()
                query = """delete from stock_move_line where id ={}""".format(move_line.id)
                self._cr.execute(query=query)
        else:
            # Scenario 2: Lot NOT delivered by correct SO
            # Delete all wrong delivery lines
            for move_line in wrong_move_lines:
                # move_line.unlink()
                query="""delete from stock_move_line where id ={}""".format(move_line.id)
                self._cr.execute(query=query)

            # Find the last transfer for this lot and create stock.quant record
            # get_quant_data=self.env['stock.quant'].sudo().search([('lot_id','=',lot.id),('location_id','not in',[4,5]),('quantity','>',0)])
            # get_quant_data.unlink()
            self._create_stock_quant_from_last_transfer(lot, sod_moves)

    def _check_lot_delivered_by_correct_so(self, lot, sod_moves,related_so):
        """
        Check if the given lot has been delivered by the correct service order.
        Returns True if the lot was delivered by the correct SO.
        """
        query="""select fs.id from field_service fs
                 left join stock_move sm on sm.so_reference=fs.id
                 where fs.id in {} and sm.location_dest_id=5 and sm.state='done'""".format(str(tuple(related_so.ids)).replace(',)',')'))
        self._cr.execute(query=query)
        so_delivery_done=[line[0] for line in self._cr.fetchall()]

        so_delivery_pending=[]
        for so in related_so.ids:
            if so not in so_delivery_done:
                so_delivery_pending.append(so)

        if not so_delivery_pending:
            return True
        # for move in sod_moves:
        #     lines = move.move_line_ids.filtered(lambda l: l.lot_id == lot)
        #     if not lines:
        #         continue
        #
        #     # Check if this move's picking is related to the correct service order
        #     picking = move.picking_id
        #     if picking and related_so:
        #         is_correct_so = any(id in picking.service_ids.ids for id in related_so.ids)
        #         if is_correct_so:
        #             return True

        return False

    def _create_stock_quant_from_last_transfer(self, lot, sod_moves):
        """
        Find the last transfer for the given lot and create a stock.quant record
        with product, location, lot_id, in_date, quantity, reserved_quantity.
        """
        # Find the last done SOD stock move line for this lot by create_date
        last_move_line = self.env['stock.move.line']
        get_related_transferred_so=self.env['stock.move.line'].sudo().search([('lot_id','=',lot.id),('location_dest_id','!=',5),('state','=','done')],order='id desc',limit=1)
        # for move in sod_moves:
        #     lines = move.move_line_ids.filtered(lambda l: l.lot_id == lot)
        #     if lines:
        #         candidate = lines.sorted('create_date', reverse=True)[:1]
        #         if not last_move_line or (candidate and candidate.create_date > last_move_line.create_date):
        #             last_move_line = candidate
        if get_related_transferred_so:
            last_move_line = get_related_transferred_so

        if not last_move_line:
            raise UserError(
                f"No transfer history found for lot/serial '{lot.name}'."
            )

        product = last_move_line.product_id
        location = last_move_line.location_dest_id
        quantity = last_move_line.quantity or last_move_line.product_uom_qty or 0.0
        in_date = last_move_line.date or fields.Datetime.now()

        # Check if a stock.quant already exists for this product/location/lot combination
        existing_quant = self.env['stock.quant'].search([
            ('product_id', '=', product.id),
            ('location_id', '=', location.id),
            ('lot_id', '=', lot.id),
        ], limit=1)

        if existing_quant:
            # Update existing quant
            existing_quant.write({
                'quantity': 1,
                'in_date': in_date,
                'reserved_quantity': 0.0,
            })
        else:
            # Create new stock.quant record
            self.env['stock.quant'].create({
                'product_id': product.id,
                'location_id': location.id,
                'lot_id': lot.id,
                'quantity': quantity,
                'reserved_quantity': 0.0,
                'in_date': in_date,
            })
