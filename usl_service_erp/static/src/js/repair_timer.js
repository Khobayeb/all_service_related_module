odoo.define('usl_service_erp.repair_timer', function (require) {
"use strict";

var AbstractField = require('web.AbstractField');
var core = require('web.core');
var field_registry = require('web.field_registry');
var time = require('web.time');
var _t = core._t;

var TimeCounter = AbstractField.extend({
    willStart: function () {
        var self = this;
        var def = this._rpc({
            model: 'diagnosis.repair',
            method: 'search_read',
            domain: [['id', '=', this.res_id], ['userid', '=', self.record.context['uid']]],
        }).then(function (result) {
            if (self.mode === 'readonly') {
                var currentDate = new Date();
                self.repair_duration = 0;
                _.each(result, function (data) {
                    self.repair_duration += data.repair_date_end ?
                        self._getDateDifference(data.repair_date_start, data.repair_date_end) :
                        self._getDateDifference(time.auto_str_to_date(data.repair_date_start), currentDate);
                });
            }
        });
        return $.when(this._super.apply(this, arguments), def);
    },

    destroy: function () {
        this._super.apply(this, arguments);
        clearTimeout(this.timer);
    },

    _getDateDifference: function (dateStart, dateEnd) {
        return moment(dateEnd).diff(moment(dateStart));
    },

    _render: function () {
        this._startTimeCounter();
    },

    _startTimeCounter: function () {
        var self = this;
        clearTimeout(this.timer);

        if (this.record.data.is_repair_user_working) {
            this.timer = setInterval(function () {
                self.repair_duration += 1000;
                self._startTimeCounter();
            }, 1000);
        } else {
            clearTimeout(this.timer);
        }

        this.$el.html($('<span>' + moment.utc(this.repair_duration).format("HH:mm:ss") + '</span>'));
    },
});

field_registry.add('repair_timesheet', TimeCounter);

});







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


