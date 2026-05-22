import os
import tempfile
import torch

from hugging_face_pipeline import HuggingFacePipelineHelper

INPUT_IMAGE = os.path.abspath("data/example-1.nii.gz")
MODEL_DIR = os.path.abspath("model_repo/vista3d_pretrained_model")  # 如果目录名不同，改这里
OUTPUT_DIR = os.path.abspath("out")

def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    device = torch.device("cuda:0" if torch.cuda.is_available() else "cpu")
    print("device =", device)
    print("input =", INPUT_IMAGE)
    print("model_dir =", MODEL_DIR)
    print("output_dir =", OUTPUT_DIR)

    pipeline_helper = HuggingFacePipelineHelper("vista3d")
    pipeline = pipeline_helper.init_pipeline(MODEL_DIR, device=device)

    # 官方要求至少一个 prompt：这里用 label_prompt=[3] 先跑通
    inputs = [
        {
            "image": INPUT_IMAGE,
            "label_prompt": [3],
        }
    ]

    pipeline(inputs, output_dir=OUTPUT_DIR)
    print("inference done")

if __name__ == "__main__":
    main()
