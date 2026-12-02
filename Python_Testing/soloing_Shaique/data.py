import os
# For Compressed Files
import lzma
from tqdm import tqdm

def xz_files_in_dir(directory):
    """
    This function takes a directory path as input and returns a list of all .xz files in that directory.
    """
    files=[]
    for filename in os.listdir(directory):
        if filename.endswith('.mid') and os.path.isfile(os.path.join(directory,filename)):
            files.append(filename)
    return files
    # Just returns a list of the string reperesematiom of all the filenames in the directory having .xz at the end, so we can again definitely loop over them.

# But how do we fetch .mid? is .midi better or .xml? .mid is better
folder_path="/mnt/music/PHD_Prep/github/cogWALLs2384/Python_Testing/soloing_Shaique/maestro-v3.0.0"