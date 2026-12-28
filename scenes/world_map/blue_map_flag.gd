extends Node2D

var _lighting_star_count: int = 0

func setup(lighting_star_count: int) -> void:
	_lighting_star_count = lighting_star_count
	
func _ready() -> void:
	var stars:Array[Sprite2D] = [$FirstStar,$SecondStar,$ThirdStar]
	for index in _lighting_star_count:
		stars[index].visible = true
		
func _on_mouse_capture_area_2d_mouse_entered() -> void:
	$Static.visible = true
	$Timer.stop()
	$Animation.stop()
	$Animation.visible = false

func _on_mouse_capture_area_2d_mouse_exited() -> void:
	$Static.visible = false
	$Animation.play()
	$Animation.visible = true

func _on_timer_timeout() -> void:
	$Animation.play()
	_start_timer()

func _start_timer() -> void:
	var interval = randi_range(4,8)
	$Timer.start(interval)

func _on_animation_animation_finished() -> void:
	_start_timer()
