import os
from pipeline import run_pipeline

if __name__ == "__main__":
    # path absolut
    base_dir = os.path.dirname(os.path.abspath(__file__))
    
    #get path file
    JOB_PATH  = os.path.join(base_dir, "..", "data", "requirement", "Vacancy.pdf")
    CV_FOLDER = os.path.join(base_dir, "..", "data", "cv")
    OUTPUT    = os.path.join(base_dir, "..", "data", "result")
    
    # clean path
    JOB_PATH = os.path.normpath(JOB_PATH)
    CV_FOLDER = os.path.normpath(CV_FOLDER)
    OUTPUT = os.path.normpath(OUTPUT)

    run_pipeline(JOB_PATH, CV_FOLDER, OUTPUT)