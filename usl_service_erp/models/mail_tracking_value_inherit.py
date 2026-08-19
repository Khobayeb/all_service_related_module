# -*- coding: utf-8 -*-
from odoo import api, models


class MailTrackingValue(models.Model):
    _inherit = 'mail.tracking.value'

    @api.model
    def _create_tracking_values(self, initial_value, new_value, col_name, col_info, record):
        """Avoid KeyError when tracked Selection values are missing from fields_get (e.g. new keys)."""
        if col_info.get('type') == 'selection':
            col_info = dict(col_info)
            merged = dict(col_info.get('selection') or [])
            field = record._fields.get(col_name)
            if field and field.type == 'selection':
                raw_sel = field.selection
                if isinstance(raw_sel, (list, tuple)):
                    for key, label in raw_sel:
                        merged.setdefault(key, label)
                else:
                    for key, label in field._description_selection(record.env):
                        merged.setdefault(key, label)
            for val in (initial_value, new_value):
                if val:
                    merged.setdefault(val, val)
            col_info['selection'] = list(merged.items())
        return super()._create_tracking_values(
            initial_value, new_value, col_name, col_info, record
        )
