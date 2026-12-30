extends Node2D

var _lighting_star_count: int = 0
var _current_static : Sprite2D = null
var _current_animation: AnimatedSprite2D = null
var _is_played : bool = false

func refresh(is_played : bool,lighting_star_count: int = 0) -> void:
	_is_played = is_played
	_lighting_star_count = lighting_star_count
	_refresh()

func _refresh() -> void:
	if _is_played:
		$BlueStatic.visible = true
		$BlueAnimation.visible = true
		$RedStatic.visible = false
		$RedAnimation.visible = false
		$RedAnimation.stop()
		_current_static = $BlueStatic
		_current_animation = $BlueAnimation
		var stars:Array[Sprite2D] = [$FirstStar,$SecondStar,$ThirdStar]
		for index in _lighting_star_count:
			stars[index].visible = true
	else:
		$BlueStatic.visible = false
		$BlueAnimation.visible = false
		$BlueAnimation.stop()
		$RedStatic.visible = true
		$RedAnimation.visible = true
		_current_static = $RedStatic
		_current_animation = $RedAnimation
	
func _ready() -> void:
	_refresh()
		
func _on_mouse_capture_area_2d_mouse_entered() -> void:
	_show_static()

func _on_mouse_capture_area_2d_mouse_exited() -> void:
	_show_animation()

func _on_timer_timeout() -> void:
	_show_animation()

func _start_timer() -> void:
	var interval = randi_range(4,8)
	$Timer.start(interval)
	
func _on_animation_finished() -> void:
	_show_static()
	_start_timer()

func _show_static() -> void:
	_current_static.visible = true
	$Timer.stop()
	_current_animation.stop()
	_current_animation.visible = false
	
func _show_animation() -> void:
	_current_static.visible = false
	_current_animation.visible = true
	_current_animation.play()
	
