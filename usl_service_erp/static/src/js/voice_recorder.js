odoo.define('usl_service_erp.voice_recorder', function (require) {
    "use strict";

    var rpc = require('web.rpc');
    const startButton = document.getElementsByClassName('start-record');
    const stopButton = document.getElementsByClassName('stop-record');
    const audioPreview = document.getElementById('audio-preview');
    $(document).on('click', '#start-record', function(){

     console.log("test....")
    });

    function assign(){
     console.log("test....")
    }

//            let mediaRecorder;
//            let audioChunks = [];
//
//            // Request microphone access
//            navigator.mediaDevices.getUserMedia({ audio: true })
//                .then((stream) => {
//                    mediaRecorder = new MediaRecorder(stream);
//
//                    startButton.addEventListener('click', () => {
//                        console.log('print.........')
//                        mediaRecorder.start();
//                        audioChunks = [];
//                        startButton.style.display = 'none';
//                        stopButton.style.display = 'inline';
//                    });
//
//                    stopButton.addEventListener('click', () => {
//                        mediaRecorder.stop();
//                        startButton.style.display = 'inline';
//                        stopButton.style.display = 'none';
//                    });
//
//                    mediaRecorder.ondataavailable = (event) => {
//                        audioChunks.push(event.data);
//                    };
//
//                    mediaRecorder.onstop = () => {
//                        const audioBlob = new Blob(audioChunks, { type: 'audio/wav' });
//                        const audioUrl = URL.createObjectURL(audioBlob);
//                        audioPreview.src = audioUrl;
//                        audioPreview.style.display = 'inline';
//
//                        // Save to server if necessary
//                        this._uploadAudio(audioBlob);
//                    };
//                })
//                .catch((error) => {
//                    alert("Microphone access is required for recording.");
//                });
//        },
//
//        _uploadAudio: function (audioBlob) {
//            const formData = new FormData();
//            formData.append('audio', audioBlob, 'recording.wav');
//
//            // Make an RPC call to upload the file
//            this._rpc({
//                route: '/web/audio/upload',
//                params: { formData: formData },
//            }).then((result) => {
//                console.log('Audio uploaded:', result);
//            }).catch((error) => {
//                console.error('Audio upload failed:', error);
//            });
//        },
//    });
//
//    fieldRegistry.add('voice_recorder', VoiceRecorderField);
});
