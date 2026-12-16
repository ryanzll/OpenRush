extends Control

var cur_splash_index:int = 0
# Called when the node enters the scene tree for the first time.
func _ready() -> void:
	var company_logo_texture = AtlasDB.get_frame("screen_splash", "logo_image")
	
	var company_name_texture = AtlasDB.get_frame("screen_splash", "logo_text")
	$CenterContainer/HBoxContainer/LogoControl/CompanyLogo.texture = company_logo_texture.texture
	$CenterContainer/HBoxContainer/CompanyName.texture = company_name_texture.texture
	$EndTimer.start()
	$SplashStartTimer.start()

# Called every frame. 'delta' is the elapsed time since the previous frame.
func _process(_delta: float) -> void:
	pass


func _on_timer_timeout() -> void:
	pass # Replace with function body.


func _on_splash_start_timer_timeout() -> void:
	$SplashStartTimer.stop()
	$SplashIntervalTimer.start()
	

func _on_end_timer_timeout() -> void:
	$EndTimer.stop()


func _on_splash_interval_timer_timeout() -> void:
	cur_splash_index +=1
	var splash_name: String = "logo_image_shine_%04d" % cur_splash_index
	var company_logo_shine_texture = AtlasDB.get_frame("screen_splash", splash_name)
	$CenterContainer/HBoxContainer/LogoControl/LogoSplash.texture = company_logo_shine_texture.texture
	if cur_splash_index >= 16:
		$SplashIntervalTimer.stop()
