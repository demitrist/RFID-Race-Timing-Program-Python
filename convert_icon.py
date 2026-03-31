from PIL import Image
img = Image.open('assets/chiptimer_logo.png')
img.save('assets/chiptimer.ico', format='ICO', sizes=[(16,16),(32,32),(48,48),(64,64),(128,128),(256,256)])
print("Icon saved: assets/chiptimer.ico")
