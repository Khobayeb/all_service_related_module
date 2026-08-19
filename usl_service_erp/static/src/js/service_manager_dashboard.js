odoo.define('usl_service_erp.ServiceManagerDashBoard', function (require){
"use strict";
var AbstractAction = require('web.AbstractAction');
var core = require('web.core');
var QWeb = core.qweb;
var rpc = require('web.rpc');
var ajax = require('web.ajax');
var ServiceManagerDashBoard = AbstractAction.extend({
   template: 'ServiceManagerDashBoard',
       events: {
        'click #total_not_assigned_link': function(ev) {
                ev.preventDefault();
                var deptId = $(ev.currentTarget).data('dept-id');
                console.log('Department ID:', deptId);
               this.do_action({
                    type: 'ir.actions.act_window',
                    name: 'Not Assigned',
                    res_model: 'field.service',
                    domain:[['repair_status1','=',deptId]],
                    context: {'list_view_ref': 'usl_service_erp.action_field_service'},
                    views: [[false, 'list']]});
           },
        'click #total_assigned_so_link': function(ev) {
                ev.preventDefault();
                var deptId = $(ev.currentTarget).data('dept-id');
                console.log('Department ID:', deptId);
               this.do_action({
                    type: 'ir.actions.act_window',
                    name: 'Assigned',
                    res_model: 'field.service',
                    domain:[['repair_status1','=',deptId]],
                    context: {'list_view_ref': 'usl_service_erp.action_field_service'},
                    views: [[false, 'list']]});
           },
        'click #total_in_progress_so_link': function(ev) {
                ev.preventDefault();
                var deptId = $(ev.currentTarget).data('dept-id');
                console.log('Department ID:', deptId);
               this.do_action({
                    type: 'ir.actions.act_window',
                    name: 'In Progress',
                    res_model: 'field.service',
                    domain:[['repair_status1','=',deptId]],
                    context: {'list_view_ref': 'usl_service_erp.action_field_service'},
                    views: [[false, 'list']]});
           },
        'click #total_repaired_so_link': function(ev) {
                ev.preventDefault();
                var deptId = $(ev.currentTarget).data('dept-id');
                console.log('Department ID:', deptId);
               this.do_action({
                    type: 'ir.actions.act_window',
                    name: 'Repaired',
                    res_model: 'field.service',
                    domain:[['repair_status1','=',deptId]],
                    context: {'list_view_ref': 'usl_service_erp.action_field_service'},
                    views: [[false, 'list']]});
           },
        'click #total_qa_so_link': function(ev) {
                ev.preventDefault();
                var deptId = $(ev.currentTarget).data('dept-id');
                console.log('Department ID:', deptId);
               this.do_action({
                    type: 'ir.actions.act_window',
                    name: 'QA',
                    res_model: 'field.service',
                    domain:[['repair_status1','=',deptId]],
                    context: {'list_view_ref': 'usl_service_erp.action_field_service'},
                    views: [[false, 'list']]});
           },
        'click #total_re-qa_so_link': function(ev) {
                ev.preventDefault();
                var deptId = $(ev.currentTarget).data('dept-id');
                console.log('Department ID:', deptId);
               this.do_action({
                    type: 'ir.actions.act_window',
                    name: 'Re-open',
                    res_model: 'field.service',
                    domain:[['repair_status1','=',deptId]],
                    context: {'list_view_ref': 'usl_service_erp.action_field_service'},
                    views: [[false, 'list']]});
           },
        'click #total_re_delivered_so_link': function(ev) {
                ev.preventDefault();
                var deptId = $(ev.currentTarget).data('dept-id');
                console.log('Department ID:', deptId);
               this.do_action({
                    type: 'ir.actions.act_window',
                    name: 'Ready For Delivery',
                    res_model: 'field.service',
                    domain:[['repair_status1','=',deptId]],
                    context: {'list_view_ref': 'usl_service_erp.action_field_service'},
                    views: [[false, 'list']]});
           },
        'click #total_completed_so_link': function(ev) {
                ev.preventDefault();
                var deptId = $(ev.currentTarget).data('dept-id');
                console.log('Department ID:', deptId);
               this.do_action({
                    type: 'ir.actions.act_window',
                    name: 'Completed',
                    res_model: 'field.service',
                    domain:[['repair_status1','=',deptId]],
                    context: {'list_view_ref': 'usl_service_erp.action_field_service'},
                    views: [[false, 'list']]});
           },
        'click #total_engineer_enlisted_so_link': function(ev) {
                ev.preventDefault();
                var deptId = $(ev.currentTarget).data('dept-id');
                console.log('Department ID:', deptId);
               this.do_action({
                    type: 'ir.actions.act_window',
                    name: 'listed SO',
                    res_model: 'diagnosis.repair',
                    view_mode: 'kanban,list,form',
                    domain:[['userid','=',deptId]],
                    context: {'list_view_ref': 'usl_service_erp.action_diagnosis_repair'},
                    views: [[false, 'kanban']]});
           },
        'click #year_selection': 'onYearChange',
        'click #year_selection_yearly': 'onYearlyChange',
        'click #year_assign_vs_complete_selection': 'onAssignCompleteChangeYear',
        'click #year_tat_selection': 'onTatChangeYear',
        'click #month_selection': 'onMonthChange',
        'click #month_assign_vs_complete_selection': 'onMonthAssignCompleteChange',
        'click #month_tat_selection': 'onMonthTatChange',
//
//         'click .pagination-prev': 'onClickPrev',
//        'click .pagination-next': 'onClickNext',
//        'click .leave_applications_to_approve': 'leave_applications_to_approve',
    },
    onYearChange: function(ev) {
    this._render_graph_data();
    },

    onYearlyChange: function(ev) {
    this._render_graph_data_yearly();
    },

    onMonthChange: function(ev) {
    this._render_graph_data();
    },

    onAssignCompleteChangeYear: function(ev) {
    this._render_graph_data_complete_vs_assign();
    },
    onMonthAssignCompleteChange: function(ev) {
    this._render_graph_data_complete_vs_assign();
    },
    onTatChangeYear: function(ev) {
    this._render_graph_tat_data();
    },
    onMonthTatChange: function(ev) {
    this._render_graph_tat_data();
    },

     init: function(parent, context) {
       this._super(parent, context);
       this.dashboards_templates = ['ServiceManagerDashBoard'];
       this.year=0;
       this.month=0;
       this.today_sale = [];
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
               this.set("title", 'Dashboard');
               return this._super().then(function() {
                   self.render_dashboards();
                   self._render_graphs();
//                   self._render_chart_view();
               });
       },
     render_dashboards: function(){

       var self = this;
        self.$('#dataTableHover').DataTable({
                pagingType: 'full_numbers',
//                pageLength:1

        });
       _.each(this.dashboards_templates, function(template) {
               self.$('.o_pj_dashboard').append(QWeb.render(template, {widget: self}));
           });
   },
     fetch_data: function() {
                debugger;
           var self = this;
           var def1 =  this._rpc({
                   model: 'service.manager.dashboard',
                   method: 'engineer_so_data'
       }).then(function(result)
    {
      self.total_not_assigned_so= result['total_not_assigned_so'];
      self.total_assigned_so= result['total_assigned_so'];
      self.total_count_in_progress_so= result['total_count_in_progress_so'];
      self.total_count_repair_so= result['total_count_repair_so'];
      self.total_count_qa_so= result['total_count_qa_so'];
      self.total_count_re_qa_so= result['total_count_re_qa_so'];
      self.total_count_re_delivery_so= result['total_count_re_delivery_so'];
      self.total_count_complete_so= result['total_count_complete_so'];
      self.total_allocated_so = result['total_allocated_so'];
      self.total_engineer_name = result['total_engineer_name'];
      self.engineer_department = result['engineer_department'];
      self.engineer_workload = result['engineer_workload'];
   });
       return $.when(def1);
   },

   _render_graphs: function(){
        var self = this;
        self._render_graph_data();
        self._render_graph_data_yearly();
        self._render_graph_data_complete_vs_assign();
        self._render_graph_tat_data();
    },
   _render_graph_data: function () {
            var custom_charts = [];
            var self = this;
            var current_date = new Date();
            var current_month = current_date.getMonth() + 1;
            var year= parseInt($("#year_selection").val()) || new Date().getFullYear();
//            var yearly= parseInt($("#year_selection").val()) || new Date().getFullYear();
            var month = parseInt($("#month_selection").val()) || current_month;
////line Chart
            var chart_rec = self.$("#MySpikerChart");
            rpc.query({
                model: "service.manager.dashboard",
                method: "get_chart_data",
                args: [year,month],
                }).then(function(arrays){
                if (chart_rec.data('chart')) {
                    chart_rec.data('chart').destroy();
                }
                var line_chart = new Chart(chart_rec, {
                 type: 'line',
                 data: {
                  labels:arrays['labels'],
                  datasets: [{
                    label:'Completed',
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
   _render_graph_data_yearly: function () {
            var custom_charts = [];
            var self = this;
            var year= parseInt($("#year_selection_yearly").val()) || new Date().getFullYear();
            var chart_rec1 = self.$("#MylineChart1");
            rpc.query({
                model: "service.manager.dashboard",
                method: "get_chart_year_data",
                args: [year],
                }).then(function(arrays){
                if (chart_rec1.data('chart')) {
                    chart_rec1.data('chart').destroy();
                }
                var line_chart1 = new Chart(chart_rec1, {
                 type: 'line',
                 data: {
                  labels:arrays['labels'],
                  datasets: [{
                    label:'Yearly',
                    data: arrays['dat'],
                    fill: false,
                    borderColor: 'rgb(75, 192, 192)',
                    tension: 0.1,
                  }],
                  },
              });
               chart_rec1.data('chart', line_chart1);
           });
   },
   _render_graph_data_complete_vs_assign: function () {
            var custom_charts = [];
            var self = this;
            var current_date = new Date();
            var current_month = current_date.getMonth() + 1;
            var year= parseInt($("#year_assign_vs_complete_selection").val()) || new Date().getFullYear();
            var month = parseInt($("#month_assign_vs_complete_selection").val()) || current_month;
            var chart_rec = self.$("#myBarChart");
            rpc.query({
                model: "service.manager.dashboard",
                method: "get_chart_assign_vs_complete_data",
                args: [year,month],
                }).then(function(arrays){
                if (chart_rec.data('chart')) {
                    chart_rec.data('chart').destroy();
                }
                var line_chart = new Chart(chart_rec, {
                 type: 'bar',
                 data: {
                  labels:arrays['labels'],
                  datasets: [{
                    label:'Assigned',
                    data: arrays['assign_data'],
                    backgroundColor: [
                                          'rgba(54, 162, 235, 0.2)',
                                          'rgba(255, 99, 132, 0.2)',
                                          'rgba(255, 159, 64, 0.2)',
                                          'rgba(255, 205, 86, 0.2)',
                                          'rgba(75, 192, 192, 0.2)',
                                          'rgba(54, 162, 235, 0.2)',
                                          'rgba(153, 102, 255, 0.2)',
                                          'rgba(201, 203, 207, 0.2)' ],
                        borderColor: ['rgb(255, 99, 132)',
                                       'rgb(255, 159, 64)',
                                       'rgb(255, 205, 86)',
                                       'rgb(75, 192, 192)',
                                       'rgb(54, 162, 235)',
                                       'rgb(153, 102, 255)',
                                       'rgb(201, 203, 207)' ],
                        borderWidth: 1
                  },
                  {
                    label:'Completed',
                    data: arrays['complete_data'],
                    backgroundColor: [    'rgba(75, 192, 192, 0.2)',
                                          'rgba(54, 162, 235, 0.2)',
                                          'rgba(153, 102, 255, 0.2)',
                                          'rgba(201, 203, 207, 0.2)',
                                          'rgba(54, 162, 235, 0.2)',
                                          'rgba(255, 99, 132, 0.2)',
                                          'rgba(255, 159, 64, 0.2)',
                                          'rgba(255, 205, 86, 0.2)'],
                    borderColor: [  'rgb(255, 205, 86)',
                                   'rgb(75, 192, 192)',
                                   'rgb(54, 162, 235)',
                                   'rgb(153, 102, 255)',
                                   'rgb(255, 99, 132)',
                                   'rgb(255, 159, 64)',
                                   'rgb(201, 203, 207)' ],
                        borderWidth: 1
                  }],
                  },
                  options: {
                     indexAxis: 'y',
                     plugins:{
                     title: {
                    display: true,
//                    text: 'BarChart',
                    padding: {}
                    },
                     legend: {display:true},
                     },
                        responsive: true,
                     },
              });
             chart_rec.data('chart', line_chart);;
           });
   },
   _render_graph_tat_data: function () {
            var custom_charts = [];
            var self = this;
            var current_date = new Date();
            var current_month = current_date.getMonth() + 1;
            var year= parseInt($("#year_tat_selection").val()) || new Date().getFullYear();
            var month = parseInt($("#month_tat_selection").val()) || current_month;
////Tat Chart
            var chart_rec = self.$("#MyTatChart");
            rpc.query({
                model: "service.manager.dashboard",
                method: "get_chart_tat_data",
                args: [year,month],
                }).then(function(arrays){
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


})
core.action_registry.add('service_manager_dashboard_tag', ServiceManagerDashBoard);
return ServiceManagerDashBoard;
})