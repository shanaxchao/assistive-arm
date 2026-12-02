MODEL_ID = "IDEA-Research/grounding-dino-tiny"


def load_detector(labels, threshold):
    import torch
    from transformers import AutoModelForZeroShotObjectDetection, AutoProcessor

    print(f"Loading {MODEL_ID}…", flush=True)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    processor = AutoProcessor.from_pretrained(MODEL_ID)
    model = AutoModelForZeroShotObjectDetection.from_pretrained(MODEL_ID).to(device)
    model.eval()
    prompt = ". ".join(labels) + "."

    @torch.inference_mode()
    def detect(image):
        inputs = processor(images=image, text=prompt, return_tensors="pt").to(device)
        outputs = model(**inputs)
        result = processor.post_process_grounded_object_detection(
            outputs,
            inputs.input_ids,
            threshold=threshold,
            text_threshold=0.3,
            target_sizes=[(image.height, image.width)],
        )[0]
        return list(zip(result["text_labels"], result["scores"].tolist(), result["boxes"].tolist()))

    return detect
