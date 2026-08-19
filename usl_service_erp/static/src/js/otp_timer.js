odoo.define('usl_service_erp.otp_timer', function (require) {
    "use strict";

    var core = require('web.core');
    var FormController = require('web.FormController');
    var rpc = require('web.rpc');

    FormController.include({
        renderButtons: function($node) {
            this._super($node);

            function startTimer(duration, display) {
                var timer = duration, minutes, seconds;

                var interval = setInterval(function () {
                    minutes = parseInt(timer / 60, 10);
                    seconds = parseInt(timer % 60, 10);

                    minutes = minutes < 10 ? "0" + minutes : minutes;
                    seconds = seconds < 10 ? "0" + seconds : seconds;

                    display.text("You can retry sending OTP in " + minutes + ":" + seconds);
                    const btn_send_otp = document.getElementById('btn-otp-send');
                    const status_log_success = document.getElementsByName('status_log_success');

                    if (btn_send_otp && status_log_success && status_log_success[0].textContent !== '') {
                        btn_send_otp.setAttribute('disabled', true);
                    }

                    if (--timer < 0) {
                        clearInterval(interval);
                        btn_send_otp.removeAttribute('disabled');
                    }
                }, 1000);
            }

            $(document).ready(function () {
                var display = $('#timer');
                var otpButton = $('button[name="action_send_otp"]');
                const status_log_success = document.getElementsByName('status_log_success');

                if (status_log_success && status_log_success[0] && status_log_success[0].textContent !== '') {
                    rpc.query({
                        route: '/get_otp_lifespan',
                        params: {},
                    }).then(function (result) {
                        var otpExpirationTime = result.otp_lifespan || 120;
                        startTimer(otpExpirationTime, display);
                    });
                }
            });
        },
    });
});
