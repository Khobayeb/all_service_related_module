/** @odoo-module **/

import { AbstractField } from "@web/views/fields/abstract_field";
import { registry } from "@web/core/registry";
import { _t } from "@web/core/l10n/translation";
import { useService } from "@web/core/utils/hooks";
import { onWillStart, onWillUnmount } from "@odoo/owl";

export class TimeCounter extends AbstractField {
    setup() {
        super.setup();
        this.orm = useService("orm");
        this.user = useService("user");
        this.duration = 0;
        this.timer = null;
        
        onWillStart(() => this._loadData());
        onWillUnmount(() => this._clearTimer());
    }

    async _loadData() {
        if (this.props.mode === 'readonly') {
            const result = await this.orm.searchRead(
                'diagnosis.repair',
                [['id', '=', this.props.record.resId], ['userid', '=', this.user.userId]],
                ['date_start', 'date_end']
            );
            
            const currentDate = new Date();
            this.duration = 0;
            
            for (const data of result) {
                this.duration += data.date_end ?
                    this._getDateDifference(data.date_start, data.date_end) :
                    this._getDateDifference(data.date_start, currentDate);
            }
        }
    }

    _getDateDifference(dateStart, dateEnd) {
        return moment(dateEnd).diff(moment(dateStart));
    }

    _clearTimer() {
        if (this.timer) {
            clearInterval(this.timer);
            this.timer = null;
        }
    }

    _startTimeCounter() {
        this._clearTimer();

        if (this.props.record.data.is_user_working) {
            this.timer = setInterval(() => {
                this.duration += 1000;
                this.render();
            }, 1000);
        }

        this.render();
    }

    render() {
        const formattedTime = moment.utc(this.duration).format("HH:mm:ss");
        this.el.innerHTML = `<span>${formattedTime}</span>`;
    }

    onMounted() {
        this._startTimeCounter();
    }

    onWillUnmount() {
        this._clearTimer();
    }
}

TimeCounter.template = xml`
    <span class="o_field_timesheet_uoms"></span>
`;

registry.category("fields").add("timesheet_uoms", TimeCounter);







//odoo.define('usl_service_erp.timer', function (require) {
//"use strict";
//var AbstractField = require('web.AbstractField');
//var core = require('web.core');
//var field_registry = require('web.field_registry');
//var time = require('web.time');
//var FieldManagerMixin = require('web.FieldManagerMixin');
//
//var _t = core._t;
//
////  $(document).on('click','#timer', function(){
////  if ($(this).hasClass('btn-secondary'))
////  { $(this).removeClass('btn-secondary');
////    $(this).addClass('btn-primary');
////  }
////    });
//
//var TimeCounter  = AbstractField.extend({
//
//        willStart: function () {
//        var self = this;
//        var def = this._rpc({
//            model: 'diagnosis.repair',
//            method: 'search_read',
////            domain:  [['order_id', '=', this.res_id], ['user_id', '=', self.record.context['uid']]],
//        }).then(function (result) {
//            debugger;
//            if (self.mode === 'readonly') {
//                var currentDate = new Date();
//                self.duration = 0;
//                _.each(result, function (data) {
//                    self.duration += data.date_end ?
//                        self._getDateDifference(data.date_start, data.date_end):
//                        self._getDateDifference(time.auto_str_to_date(data.date_start), currentDate);
//                });
//            }
//        });
//        return $.when(this._super.apply(this, arguments), def);
//    },
//    destroy: function () {
//        this._super.apply(this, arguments);
//        clearTimeout(this.timer);
//    },
//    isSet: function () {
//        return true;
//    },
//    _getDateDifference: function (dateStart, dateEnd) {
//        return moment(dateEnd).diff(moment(dateStart));
//    },
//
//    _render: function () {
//        this._startTimeCounter();
//    },
//    _startTimeCounter: function () {
//        var self = this;
//        clearTimeout(this.timer);
//        if (this.record.data.is_user_working) {
//            this.timer = setTimeout(function () {
//                self.duration += 1000;
//                self._startTimeCounter();
//            }, 1000);
//        } else {
//            clearTimeout(this.timer);
//        }
//        this.$el.html($('<span>' + moment.utc(this.duration).format("HH:mm:ss") + '</span>'));
//    },
//});
//field_registry.add('timesheet_uoms', TimeCounter);
//});


