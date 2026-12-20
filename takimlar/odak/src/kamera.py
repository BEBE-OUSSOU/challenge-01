import cv2

class kamera:
    def __init__(self, camera_index=0):
        self.camera = cv2.VideoCapture(camera_index)

    def get_frame(self):
        ret, frame = self.camera.read()
        if not ret:
            raise Exception("Failed to capture frame")
        return frame

    def release(self):
        self.camera.release()