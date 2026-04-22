"""
output.py — Export data ke Excel (.xlsx)
Mendukung tiga mode: follower/following, video, comment
"""

import os
import pandas as pd
from utils import OUTPUT_FOLDER, make_filename


def save_follower(data: list, target: str, mode: str) -> tuple[str, str]:
    """
    Simpan data follower/following ke Excel.
    Kolom: Username, Bio, FollowerCount, FollowingCount, VideoCount,
           TopVideo1..5 (URL, Views, Likes)
    Return: (folder_path, file_path)
    """
    os.makedirs(OUTPUT_FOLDER, exist_ok=True)
    fname = make_filename(mode, target, "xlsx")
    fpath = os.path.join(OUTPUT_FOLDER, fname)

    # Kolom yang tampil di Excel (sesuai PRD)
    columns = [
        "Username", "Bio",
        "FollowerCount", "FollowingCount", "VideoCount",
        "TopVideo1_URL", "TopVideo1_Views", "TopVideo1_Likes",
        "TopVideo2_URL", "TopVideo2_Views", "TopVideo2_Likes",
        "TopVideo3_URL", "TopVideo3_Views", "TopVideo3_Likes",
        "TopVideo4_URL", "TopVideo4_Views", "TopVideo4_Likes",
        "TopVideo5_URL", "TopVideo5_Views", "TopVideo5_Likes",
    ]

    df = pd.DataFrame(data)
    # Pastikan semua kolom ada, isi kosong jika tidak
    for col in columns:
        if col not in df.columns:
            df[col] = ""

    df = df[columns]
    if "FollowerCount" in df.columns:
        df = df.sort_values("FollowerCount", ascending=False).reset_index(drop=True)

    df.to_excel(fpath, index=False, engine="openpyxl")
    return OUTPUT_FOLDER, fpath


def save_video(data: list, target: str) -> tuple[str, str]:
    """
    Simpan data video konten ke Excel.
    Kolom: VideoURL, LikeCount, ViewCount, CommentCount, PostedAt
    Return: (folder_path, file_path)
    """
    os.makedirs(OUTPUT_FOLDER, exist_ok=True)
    fname = make_filename("video", target, "xlsx")
    fpath = os.path.join(OUTPUT_FOLDER, fname)

    columns = ["VideoURL", "LikeCount", "ViewCount", "CommentCount", "PostedAt"]
    df = pd.DataFrame(data)
    for col in columns:
        if col not in df.columns:
            df[col] = ""

    df = df[columns]
    df.to_excel(fpath, index=False, engine="openpyxl")
    return OUTPUT_FOLDER, fpath


def save_comment(data: list, video_id: str) -> tuple[str, str]:
    """
    Simpan data komentar ke Excel.
    Kolom: CommentDate, Username, CommentText, LikeCount, ReplyCount
    Return: (folder_path, file_path)
    """
    os.makedirs(OUTPUT_FOLDER, exist_ok=True)
    fname = make_filename("comment", video_id, "xlsx")
    fpath = os.path.join(OUTPUT_FOLDER, fname)

    columns = ["CommentDate", "Username", "CommentText", "LikeCount", "ReplyCount"]
    df = pd.DataFrame(data)
    for col in columns:
        if col not in df.columns:
            df[col] = ""

    df = df[columns]
    df.to_excel(fpath, index=False, engine="openpyxl")
    return OUTPUT_FOLDER, fpath
