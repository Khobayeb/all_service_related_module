from odoo import api, fields, models, _


class SymptomsType(models.Model):
    _name = "symptoms.type"
    _description = "Symptoms Type"
    _rec_name = "display_name"
    _inherit = ['mail.thread', 'mail.activity.mixin']

    symptom = fields.Char(string='Symptom', tracking=True)
    active = fields.Boolean(string='Active', default=True, copy=False, tracking=True)
    company_id = fields.Many2one('res.company', default=lambda self: self.env.company)
    possible_solution_lines_ids = fields.One2many('possible.solution.lines', 'symptoms_type',
                                                  string="Possible solution")
    defect_type = fields.Many2one('defect.type', string="Defect Type", tracking=True)
    brand_id = fields.Many2one('product.brand', string="Brand", tracking=True)
    certification_ids = fields.Many2many('engineer.certification','symptom_type_certification_rel', string="Certifications")
    skill_ids = fields.Many2many('engineer.skills', string="Need Skills For Solution")
    symptom_code = fields.Char(string="Symptom Code")
    # Computed field for display name
    display_name = fields.Char(string="Display Name", compute="_compute_display_name", store=True)

    @api.depends('symptom_code', 'symptom')
    def _compute_display_name(self):
        for record in self:
            if record.symptom_code and record.symptom:
                record.display_name = f"{record.symptom} [ {record.symptom_code} ]"
            elif record.symptom_code:
                record.display_name = record.symptom_code
            elif record.symptom:
                record.display_name = record.symptom
            else:
                record.display_name = "New Symptom"

    @api.model
    def name_search(self, name="", args=None, operator="ilike", limit=100):
        # Make a search with default criteria
        names1 = super(models.Model, self).name_search(
            name=name, args=args, operator=operator, limit=limit
        )
        # Make the other search
        names2 = []
        if name and self.env.context.get('default_is_so_form'):
            domain = [("symptom", "=ilike", name + "%")]
            if args:
                domain.extend(list(args))
            names2 = self.search(domain, limit=limit).name_get()
        # Merge both results
        return list(set(names1) | set(names2))[:limit]

    def name_get(self):
        res = []
        for rec in self:
            symptom = rec.symptom
            if rec.symptom_code and self.env.context.get('default_is_so_form'):
                symptom = "{} [{}]".format(symptom, rec.symptom_code)
            res.append((rec.id, symptom))
        return res

    class PossibleSoultionLines(models.Model):
        _name = "possible.solution.lines"
        _description = "Possible Soultion Lines"
        _rec_name = "possible_solution"

        # possible_solution = fields.Many2one('possible.solution',string='Possible Soultion')
        possible_solution = fields.Char(string='Possible Solution')
        symptoms_type = fields.Many2one('symptoms.type', string="Symptoms Type")


class ReasonType(models.Model):
    _name = "reasons.type"
    _rec_name = "reason"
    _inherit = ['mail.thread', 'mail.activity.mixin']

    reason = fields.Char(string='Reason', tracking=True)
    active = fields.Boolean(string='Active', default=True, copy=False, tracking=True)
    company_id = fields.Many2one('res.company', default=lambda self: self.env.company)