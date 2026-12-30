extends Node2D

var _total_time:int = 2 # two seconds

func _ready() -> void:
	_start_progress_timer()

func _start_progress_timer() -> void:
	var average_interval = float(_total_time) / 100
	var next_interval = randf_range(average_interval / 5, average_interval * 5)
	$Timer.start(next_interval)
	
func _on_timer_timeout() -> void:
	if $TextureProgressBar.value >= 100:
		return
	
	$TextureProgressBar.value += 1
	_start_progress_timer()
