$(document).ready(function() {
    
    $('.alert').delay(3000).fadeOut('slow');
    
    let studyStartTime = null;
    let chapterId = null;
    
    function startStudyTimer() {
        studyStartTime = new Date();
    }
    
    function stopStudyTimer() {
        if (studyStartTime) {
            const endTime = new Date();
            const duration = Math.floor((endTime - studyStartTime) / 1000);
            return duration;
        }
        return 0;
    }
    
    window.startChapterStudy = function(id) {
        chapterId = id;
        startStudyTimer();
    };
    
    window.markChapterComplete = function() {
        if (chapterId && studyStartTime) {
            const duration = stopStudyTimer();
            
            $.ajax({
                url: '/course/chapter/' + chapterId + '/study',
                method: 'POST',
                contentType: 'application/json',
                data: JSON.stringify({
                    duration: duration,
                    is_completed: true
                }),
                success: function(response) {
                    if (response.success) {
                        showToast('章节已完成！', 'success');
                        setTimeout(function() {
                            location.reload();
                        }, 1000);
                    }
                },
                error: function() {
                    showToast('保存失败，请重试', 'danger');
                }
            });
        }
    };
    
    window.saveStudyProgress = function() {
        if (chapterId && studyStartTime) {
            const duration = stopStudyTimer();
            studyStartTime = new Date();
            
            $.ajax({
                url: '/course/chapter/' + chapterId + '/study',
                method: 'POST',
                contentType: 'application/json',
                data: JSON.stringify({
                    duration: duration,
                    is_completed: false
                }),
                success: function(response) {
                    console.log('Progress saved');
                }
            });
        }
    };
    
    function showToast(message, type) {
        const toast = $('<div class="alert alert-' + type + ' alert-dismissible fade show position-fixed" style="top: 80px; right: 20px; z-index: 9999;"></div>');
        toast.text(message);
        toast.append('<button type="button" class="btn-close" data-bs-dismiss="alert"></button>');
        $('body').append(toast);
        toast.delay(3000).fadeOut('slow', function() {
            $(this).remove();
        });
    }
    
    setInterval(function() {
        if (chapterId && studyStartTime) {
            saveStudyProgress();
        }
    }, 60000);
    
    $('.quiz-option').on('click', function() {
        const $this = $(this);
        const $input = $this.find('input[type="radio"], input[type="checkbox"]');
        
        if ($input.is(':radio')) {
            const name = $input.attr('name');
            $('input[name="' + name + '"]').closest('.quiz-option').removeClass('selected');
            $this.addClass('selected');
            $input.prop('checked', true);
        } else {
            $this.toggleClass('selected');
            $input.prop('checked', $this.hasClass('selected'));
        }
    });
    
    $('.quiz-option input').on('change', function() {
        const $option = $(this).closest('.quiz-option');
        if ($(this).is(':checked')) {
            $option.addClass('selected');
        } else {
            $option.removeClass('selected');
        }
    });
    
    window.startCountdown = function(seconds) {
        let remaining = seconds;
        const $timer = $('.timer-display');
        
        function updateTimer() {
            const minutes = Math.floor(remaining / 60);
            const secs = remaining % 60;
            $timer.text(minutes.toString().padStart(2, '0') + ':' + secs.toString().padStart(2, '0'));
            
            if (remaining < 60) {
                $timer.addClass('warning');
            }
            
            if (remaining <= 0) {
                clearInterval(timerInterval);
                $('#quiz-form').submit();
            }
            
            remaining--;
        }
        
        updateTimer();
        const timerInterval = setInterval(updateTimer, 1000);
        
        return timerInterval;
    };
    
    window.confirmSubmit = function(message) {
        return confirm(message || '确定要提交吗？');
    };
    
    $('.delete-btn').on('click', function(e) {
        e.preventDefault();
        const form = $(this).closest('form');
        
        if (confirm('确定要删除吗？此操作不可恢复。')) {
            form.submit();
        }
    });
    
    function formatFileSize(bytes) {
        if (bytes === 0) return '0 Bytes';
        const k = 1024;
        const sizes = ['Bytes', 'KB', 'MB', 'GB'];
        const i = Math.floor(Math.log(bytes) / Math.log(k));
        return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
    }
    
    $('input[type="file"]').on('change', function() {
        const file = this.files[0];
        if (file) {
            const $label = $(this).siblings('.file-label');
            if ($label.length) {
                $label.text(file.name + ' (' + formatFileSize(file.size) + ')');
            }
        }
    });
    
    $('.btn-toggle').on('click', function() {
        const target = $(this).data('target');
        $(target).toggle();
    });
    
    $('[data-toggle="tooltip"]').tooltip();
    
    $('[data-toggle="popover"]').popover();
    
    function validateEmail(email) {
        const re = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
        return re.test(email);
    }
    
    function validatePassword(password) {
        return password.length >= 6;
    }
    
    $('form').on('submit', function(e) {
        const $this = $(this);
        let valid = true;
        
        $this.find('[data-required="true"]').each(function() {
            if (!$(this).val().trim()) {
                valid = false;
                $(this).addClass('is-invalid');
            } else {
                $(this).removeClass('is-invalid');
            }
        });
        
        $this.find('[data-email="true"]').each(function() {
            if ($(this).val() && !validateEmail($(this).val())) {
                valid = false;
                $(this).addClass('is-invalid');
            }
        });
        
        if (!valid) {
            e.preventDefault();
            showToast('请填写所有必填项', 'danger');
        }
    });
    
    $('.modal').on('shown.bs.modal', function() {
        $(this).find('input, textarea, select').first().focus();
    });
    
    function formatDateTime(dateStr) {
        const date = new Date(dateStr);
        return date.toLocaleString('zh-CN', {
            year: 'numeric',
            month: '2-digit',
            day: '2-digit',
            hour: '2-digit',
            minute: '2-digit'
        });
    }
    
    window.formatDuration = function(seconds) {
        if (seconds < 60) {
            return seconds + ' 秒';
        } else if (seconds < 3600) {
            return Math.floor(seconds / 60) + ' 分钟';
        } else {
            const hours = Math.floor(seconds / 3600);
            const minutes = Math.floor((seconds % 3600) / 60);
            return hours + ' 小时 ' + minutes + ' 分钟';
        }
    };
    
    $('.progress-bar').each(function() {
        const $this = $(this);
        const targetWidth = $this.data('width') || $this.attr('aria-valuenow');
        if (targetWidth) {
            $this.css('width', '0%');
            setTimeout(function() {
                $this.css('width', targetWidth + '%');
            }, 100);
        }
    });
});
