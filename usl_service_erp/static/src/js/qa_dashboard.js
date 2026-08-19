odoo.define('usl_service_erp.QA_Dashboard', function (require){
"use strict";
var AbstractAction = require('web.AbstractAction');
var core = require('web.core');
var QWeb = core.qweb;
var rpc = require('web.rpc');
var ajax = require('web.ajax');
var QADashBoard = AbstractAction.extend({
   template: 'QADashBoard',
       events: {
       'click #total_receive_pending_link': function(ev) {
                ev.preventDefault();
//                var deptId = $(ev.currentTarget).data('dept-id');
//                console.log('Department ID:', deptId);
               this.do_action({
                    type: 'ir.actions.act_window',
                    name: 'Receive Pending',
                    res_model: 'stock.picking',
                    domain:[['custom_operation_transfer','=',true],['state','!=','done']],
                    context: {'list_view_ref': 'usl_service_erp.action_transfer_order_receive'},
                    views: [[false, 'list'], [false, 'form']]});
           },
        'click #total_assigned_pending_link': function(ev) {
                ev.preventDefault();
                var deptId = $(ev.currentTarget).data('dept-id');
                console.log('Department ID:', deptId);
               this.do_action({
                    type: 'ir.actions.act_window',
                    name: 'Assigned Pending',
                    res_model: 'quality.assurance',
                    domain:[['repair_status_id','=',deptId]],
                    context: {'kanban_view_ref': 'usl_service_erp.action_view_quality_assurance_data'},
                    views: [[false, 'kanban'], [false, 'form']]});
           },
        'click #total_assigned_qa_link': function(ev) {
                ev.preventDefault();
                var deptId = $(ev.currentTarget).data('dept-id');
                console.log('Department ID:', deptId);
               this.do_action({
                    type: 'ir.actions.act_window',
                    name: 'QA Assigned',
                    res_model: 'quality.assurance',
                    domain:[['repair_status_id','=',deptId]],
                    context: {'kanban_view_ref': 'usl_service_erp.action_view_quality_assurance_data'},
                    views: [[false, 'kanban'],[false, 'form']]});
           },
      'click #total_qa_reopen_link': function(ev) {
                ev.preventDefault();
                var deptId = $(ev.currentTarget).data('dept-id');
                console.log('Department ID:', deptId);
               this.do_action({
                    type: 'ir.actions.act_window',
                    name: 'QA Reopen',
                    res_model: 'quality.assurance',
                    domain:[['repair_status_id','=',deptId]],
                    context: {'kanban_view_ref': 'usl_service_erp.action_view_quality_assurance_data'},
                    views: [[false, 'kanban'],[false, 'form']]});
           },
     'click #total_qa_completed_link': function(ev) {
                ev.preventDefault();
                var deptId = $(ev.currentTarget).data('dept-id');
                console.log('Department ID:', deptId);
               this.do_action({
                    type: 'ir.actions.act_window',
                    name: 'QA Completed',
                    res_model: 'quality.assurance',
                    domain:[['repair_status_id','=',deptId]],
                    context: {'kanban_view_ref': 'usl_service_erp.action_view_quality_assurance_data'},
                    views: [[false, 'kanban'],[false, 'form']]});
           },
     'click #total_qa_ready_transfer_link': function(ev) {
                ev.preventDefault();
                var deptId = $(ev.currentTarget).data('dept-id');
                console.log('Department ID:', deptId);
               this.do_action({
                    type: 'ir.actions.act_window',
                    name: 'QA Ready Transfer',
                    res_model: 'quality.assurance',
                    domain:[['repair_status_id','=',deptId]],
                    context: {'kanban_view_ref': 'usl_service_erp.action_view_quality_assurance_data'},
                    views: [[false, 'kanban'],[false, 'form']]});
           },
    'click #total_qa_pending_transfer_link': function(ev) {
                ev.preventDefault();
//                var deptId = $(ev.currentTarget).data('dept-id');
//                console.log('Department ID:', deptId);
               this.do_action({
                    type: 'ir.actions.act_window',
                    name: 'QA Pending Transfer',
                    res_model: 'stock.picking',
                    domain:[['picking_type_code','=','incoming'],['state','!=','done']],
                    context: {'list_view_ref': 'usl_service_erp.action_order_receive'},
                    views: [[false, 'list']]});
           },
    'click #total_qa_closed_delivered_link': function(ev) {
                ev.preventDefault();
                var deptId = $(ev.currentTarget).data('dept-id');
                console.log('Department ID:', deptId);
               this.do_action({
                    type: 'ir.actions.act_window',
                    name: 'Closed/Delivered',
                    res_model: 'stock.picking',
                    domain: [['state', '=', 'done'], ['service_ids', '!=', false]],
                    context: {'action_ref': 'usl_service_erp.field_service_delivery_action'},
                    views: [[false, 'list']]});
           },
//        'click #total_probation_previous_link': function(ev) {
//                ev.preventDefault();
//                console.log('Previous End Probation');
//               this.do_action('usl_ohrms_extend.hr_probation_end_previous_employee_view_action', {
//                   additional_context: {},
//               });
//           },
//         'click #total_current_month_leave_link': function(ev) {
//                ev.preventDefault();
//                console.log('Dump');
//               this.do_action('hr_holidays.action_hr_holidays_dashboard', {
//                   additional_context: {},
//               });
//           },
//         'click #total_pending_manual_attendance_link': function(ev) {
//                ev.preventDefault();
//                console.log('Manual Attendance Pending');
//               this.do_action('usl_hrms_attendance.hr_manual_attendance_pending_view_action', {
//                   additional_context: {},
//               });
//           },
//         'click #total_pending_delay_application_link': function(ev) {
//                ev.preventDefault();
//                console.log('Delay');
//               this.do_action('usl_hrms_attendance.hr_delay_attendance_pending_view_action', {
//                   additional_context: {},
//               });
//           },
//         'click #total_pending_early_application_link': function(ev) {
//                ev.preventDefault();
//                console.log('Dump');
//               this.do_action('usl_hrms_attendance.hr_early_attendance_pending_view_action', {
//                   additional_context: {},
//               });
//           },
//         'click #total_pending_tour_application_link': function(ev) {
//                ev.preventDefault();
//                console.log('Dump');
//               this.do_action('usl_hrms_attendance.hr_tour_attendance_pending_view_action', {
//                   additional_context: {},
//               });
//           },
//         'click #total_leave_applications_to_approve_link': function(ev) {
//                ev.preventDefault();
//                var deptId = $(ev.currentTarget).data('dept-id');
//                console.log('Department ID:', deptId);
//               this.do_action({
//                    type: 'ir.actions.act_window',
//                    name: 'Department Wise Leave Application',
//                    res_model: 'hr.leave',
//                    domain:[['department_id','=',deptId]],
//                    context: {'form_view_ref': 'usl_hrms_dashboard.action_department_wise_leave_application_view'},
//                    views: [[false, 'list'], [false, 'form']]});
//           },
//
//         'click .pagination-prev': 'onClickPrev',
//        'click .pagination-next': 'onClickNext',
//        'click .leave_applications_to_approve': 'leave_applications_to_approve',

        'change #date1_selection': 'onDate1Change',
        'change #date2_selection': 'onDate2Change',
        'change #date3_selection': 'onDate3Change',
        'change #date4_selection': 'onDate4Change',
        'change #date5_selection': 'onDate5Change',
        'change #date6_selection': 'onDate6Change',
        'change #date7_selection': 'onDate7Change',
        'change #date8_selection': 'onDate8Change',
    },

    onDate1Change: function(ev) {
    this._render_assign_pending_receive_data();
    },
    onDate2Change: function(ev) {
    this._render_assign_pending_receive_data();
    },
    onDate3Change: function(ev) {
    this._render_qc_status_data();
    },
    onDate4Change: function(ev) {
    this._render_qc_status_data();
    },

    onDate5Change: function(ev) {
    this._render_graph_tat_data();
    },
    onDate6Change: function(ev) {
    this._render_graph_tat_data();
    },
    onDate7Change: function(ev) {
    this._render_graph_qc_complete_data();
    },
    onDate8Change: function(ev) {
    this._render_graph_qc_complete_data();
    },

     init: function(parent, context) {
       this._super(parent, context);
       this.dashboards_templates = ['QADashBoard'];
       this.today_sale = [];
       this.from_date=0;
       this.to_date=0;
       this.limit = 10;
       this.offset = 0;
   },
     willStart: function() {
       var self = this;
       return $.when(ajax.loadLibs(this), this._super()).then(function() {
           return self.fetch_data();
       });
   },
     start: function() {
               var self = this;
               this.set("title", 'QADashboard');
               return this._super().then(function() {
                   self.render_dashboards();
                   self._render_graphs();
    //               self._render_chart_view();
               });
       },
     render_dashboards: function(){
       var self = this;
       _.each(this.dashboards_templates, function(template) {
               self.$('.o_pj_dashboard').append(QWeb.render(template, {widget: self}));
           });
   },
     fetch_data: function() {
           var self = this;
           var current_date = new Date();
           var firstDay = new Date(current_date.getFullYear(), current_date.getMonth(), 1);
           var lastDay = new Date(current_date.getFullYear(), current_date.getMonth() + 1,0);
           var formattedFirstDay = firstDay.getFullYear() + '-' + (firstDay.getMonth() + 1).toString().padStart(2, '0') + '-' + firstDay.getDate().toString().padStart(2, '0');
           var formattedLastDay = lastDay.getFullYear() + '-' + (lastDay.getMonth() + 1).toString().padStart(2, '0') + '-' + lastDay.getDate().toString().padStart(2, '0');
           self.firstDay = formattedFirstDay;
           self.lastDay = formattedLastDay;
           var def1 =  this._rpc({
                   model: 'qa.dashboard',
                   method: 'engineer_qa_data'
       }).then(function(result)
    {
      self.total_count_receive_pending_qa= result['total_count_receive_pending_qa'];
      self.total_count_qc= result['total_count_qc'];
      self.total_count_qa_assign= result['total_count_qa_assign'];
      self.total_count_qa_reopen= result['total_count_qa_reopen'];
      self.total_count_qa_complete= result['total_count_qa_complete'];
      self.count_qa_ready= result['count_qa_ready'];
      self.total_count_qa_delivered_transfer= result['total_count_qa_delivered_transfer'];
      self.total_count_delivered_qa= result['total_count_delivered_qa'];
   });
       return $.when(def1);
   },

   _render_graphs: function(){
        var self = this;
        self._render_assign_pending_receive_data();
        self._render_qc_status_data();
        self._render_graph_tat_data();
        self._render_graph_qc_complete_data();
    },
   _render_assign_pending_receive_data: function () {
            var custom_charts = [];
            var self = this;
            var current_date = new Date();
            var firstDay = new Date(current_date.getFullYear(), current_date.getMonth(), 1);
            var lastDay = new Date(current_date.getFullYear(), current_date.getMonth() + 1,0);
            var formattedFirstDay = firstDay.getFullYear() + '-' + (firstDay.getMonth() + 1).toString().padStart(2, '0') + '-' + firstDay.getDate().toString().padStart(2, '0');
            var formattedLastDay = lastDay.getFullYear() + '-' + (lastDay.getMonth() + 1).toString().padStart(2, '0') + '-' + lastDay.getDate().toString().padStart(2, '0');
            var from_date= $("#date1_selection").val() || formattedFirstDay;
            var to_date = $("#date2_selection").val() || formattedLastDay;
////Bar Chart
            var chart_rec = self.$("#myBarChartQa");
            rpc.query({
                model: "qa.dashboard",
                method: "get_chart_data",
                 args: [from_date,to_date],
                }).then(function(arrays){
                 if (chart_rec.data('chart')) {
                chart_rec.data('chart').destroy();
                }
                var bar_chart = new Chart(chart_rec, {
                 type: 'bar',
                 data: {
                  labels:arrays['labels'],
                  datasets: [{
                    label:'Distribution Pending',
                    data: arrays['delivery_pending'],
                    backgroundColor: [
                      'rgba(255, 99, 132)',
                      'rgb(60, 179, 113)',
                      'rgba(255, 159, 64)',
                      'rgba(255, 205, 86)',
                      'rgba(75, 192, 192)',
                      'rgba(54, 162, 235)',
                      'rgba(153, 102, 255)',
                      'rgba(201, 203, 207)'
                    ],
                    borderColor: [
                      'rgb(255, 99, 132)',
                      'rgb(60, 179, 113)',
                      'rgb(255, 159, 64)',
                      'rgb(255, 205, 86)',
                      'rgb(75, 192, 192)',
                      'rgb(54, 162, 235)',
                      'rgb(153, 102, 255)',
                      'rgb(201, 203, 207)'
                    ],
                    borderWidth: 1
                  }],
                  },
                 options: {
                 plugins:{
                 title: {
                display: true,
//                text: 'BarChart',
                padding: {}
                },
                 legend: {display:true},
                 },
                    responsive: true,
                 },
              });
              chart_rec.data('chart',bar_chart);
           });
   },
   _render_qc_status_data: function () {
            var custom_charts = [];
            var self = this;
            var current_date = new Date();
            var firstDay = new Date(current_date.getFullYear(), current_date.getMonth(), 1);
            var lastDay = new Date(current_date.getFullYear(), current_date.getMonth() + 1,0);
            var formattedFirstDay = firstDay.getFullYear() + '-' + (firstDay.getMonth() + 1).toString().padStart(2, '0') + '-' + firstDay.getDate().toString().padStart(2, '0');
            var formattedLastDay = lastDay.getFullYear() + '-' + (lastDay.getMonth() + 1).toString().padStart(2, '0') + '-' + lastDay.getDate().toString().padStart(2, '0');
            var from_date= $("#date3_selection").val() || formattedFirstDay;
            var to_date = $("#date4_selection").val() || formattedLastDay;
////Bar Chart
            var chart_rec = self.$("#myQcStatusChart");
            rpc.query({
                 model: "qa.dashboard",
                 method: "get_qc_status_data",
                 args: [from_date,to_date],
                }).then(function(arrays){
                if (chart_rec.data('chart')) {
                    chart_rec.data('chart').destroy();
                }
                var bar_chart = new Chart(chart_rec, {
                 type: 'bar',
                 data: {
                  labels:arrays['labels'],
                  datasets: [{
                    label:'QC Status',
                    data: arrays['qc_status'],
                    backgroundColor: [
                      'rgba(255, 99, 132)',
                      'rgb(60, 179, 113)',
                      'rgba(255, 159, 64)',
                      'rgba(255, 205, 86)',
                      'rgba(75, 192, 192)',
                      'rgba(54, 162, 235)',
                      'rgba(153, 102, 255)',
                      'rgba(201, 203, 207)'
                    ],
                    borderColor: [
                      'rgb(255, 99, 132)',
                      'rgb(60, 179, 113)',
                      'rgb(255, 159, 64)',
                      'rgb(255, 205, 86)',
                      'rgb(75, 192, 192)',
                      'rgb(54, 162, 235)',
                      'rgb(153, 102, 255)',
                      'rgb(201, 203, 207)'
                    ],
                    borderWidth: 1
                  }],
                  },
                 options: {
                  indexAxis: 'y',
                 plugins:{
                 title: {
                display: true,
                padding: {}
                },
                 legend: {display:true},
                 },
                    responsive: true,
                 },
              });
               chart_rec.data('chart',bar_chart);
           });

////          Pie Chart
//            var chart_ad = self.$("#myPieChart");
//            rpc.query({
//                model: "hr.dashboard",
//                method: "get_pie_data",
//                }).then(function(arrays){
//                 var pie_chart = new Chart(chart_ad, {
//                 type: 'pie',
//                 data: {
//                    labels: arrays ['labels'],
//                    datasets: [{
//                    label: 'Leave Distribution',
//                    data: arrays['dat'],
//                    backgroundColor: [
//                      'rgb(255, 99, 132)',
//                      'rgb(54, 162, 235)',
//                      'rgb(255, 205, 86)',
//                      'rgb(238, 130, 238)',
//                      'rgb(60, 179, 113)',
//                      'rgba(75, 192, 192,)',
//                      'rgba(153, 102, 255)',
//                      'rgba(201, 203, 207)'
//                    ],
//                    hoverOffset: 4
//                  }]},
//                 options: {
//                 plugins:{
//                 title: {
//                display: true,
//                text: 'Chart of Leave Distribution',
//
//                },
//                 legend: {display:true},
//                 },
//                    responsive: true,
//                 },
//              });
//                 custom_charts.push(pie_chart);
//                 });
   },
   _render_graph_tat_data: function () {
            var custom_charts = [];
            var self = this;
            var current_date = new Date();
            var firstDay = new Date(current_date.getFullYear(), current_date.getMonth(), 1);
            var lastDay = new Date(current_date.getFullYear(), current_date.getMonth() + 1,0);
            var formattedFirstDay = firstDay.getFullYear() + '-' + (firstDay.getMonth() + 1).toString().padStart(2, '0') + '-' + firstDay.getDate().toString().padStart(2, '0');
            var formattedLastDay = lastDay.getFullYear() + '-' + (lastDay.getMonth() + 1).toString().padStart(2, '0') + '-' + lastDay.getDate().toString().padStart(2, '0');
            var from_date= $("#date5_selection").val() || formattedFirstDay;
            var to_date = $("#date6_selection").val() || formattedLastDay;
////Tat Chart
            var chart_rec = self.$("#MyTatChart");
            rpc.query({
                model: "qa.dashboard",
                method: "get_chart_tat_data",
//                 args: [from_date,to_date],
                }).then(function(arrays){
                if (chart_rec.data('chart')) {
                    chart_rec.data('chart').destroy();
                }
                if (chart_rec.data('chart')) {
                    chart_rec.data('chart').destroy();
                }
                var line_chart = new Chart(chart_rec, {
                 type: 'line',
                 data: {
                  labels:arrays['labels'],
                  datasets: [{
                    label:'TAT',
                    data: arrays['dat'],
                    fill: false,
                    borderColor: 'rgb(75, 192, 192)',
                    tension: 0.1,
                  }],
                  },
              });
//             custom_charts.push(line_chart);
                chart_rec.data('chart', line_chart);

           });
   },
   _render_graph_qc_complete_data: function () {
            var custom_charts = [];
            var self = this;
            var current_date = new Date();
            var firstDay = new Date(current_date.getFullYear(), current_date.getMonth(), 1);
            var lastDay = new Date(current_date.getFullYear(), current_date.getMonth() + 1,0);
            var formattedFirstDay = firstDay.getFullYear() + '-' + (firstDay.getMonth() + 1).toString().padStart(2, '0') + '-' + firstDay.getDate().toString().padStart(2, '0');
            var formattedLastDay = lastDay.getFullYear() + '-' + (lastDay.getMonth() + 1).toString().padStart(2, '0') + '-' + lastDay.getDate().toString().padStart(2, '0');
            var from_date= $("#date7_selection").val() || formattedFirstDay;
            var to_date = $("#date8_selection").val() || formattedLastDay;
////Tat Chart
            var chart_rec = self.$("#MyQcCompleteChart");
            rpc.query({
                model: "qa.dashboard",
                method: "get_chart_qc_complete_data",
                args: [from_date,to_date],
                }).then(function(arrays){
                if (chart_rec.data('chart')) {
                    chart_rec.data('chart').destroy();
                }
                var line_chart = new Chart(chart_rec, {
                 type: 'line',
                 data: {
                  labels:arrays['labels'],
                  datasets: [{
                    label:'QC Complete',
                    data: arrays['dat'],
                    fill: false,
                    borderColor: 'rgb(75, 192, 192)',
                    tension: 0.1,
                  }],
                  },
              });
//             custom_charts.push(line_chart);
                chart_rec.data('chart', line_chart);

           });
   },
})
core.action_registry.add('qa_dashboard_tag', QADashBoard);
return QADashBoard;
})