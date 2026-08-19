/** @odoo-module **/

import { registry } from "@web/core/registry";
import { CharField } from "@web/views/fields/char/char_field";
import { standardFieldProps } from "@web/views/fields/standard_field_props";
import { useInputField } from "@web/views/fields/input_field_hook";
import { Component } from "@odoo/owl";

export class EnterField extends CharField {
    static props = standardFieldProps;
    static template = "web.CharField";
    
    setup() {
        super.setup();
        useInputField({
            getValue: () => this.props.record.data[this.props.name] || "",
            refName: "input",
        });
    }

    onKeydown(ev) {
        if (ev.key === "Enter") {
            const element = document.getElementsByName(ev.target.name);
            console.log(ev.target.name);
            element[0].value = ev.target.value;
            const event = new Event('change');
            element[0].dispatchEvent(event);
            return false;
        }
        super.onKeydown(ev);
    }
}

export const enterField = {
    component: EnterField,
    displayName: "Enter Field",
    supportedTypes: ["char"],
};

registry.category("fields").add("enter_field", enterField);
