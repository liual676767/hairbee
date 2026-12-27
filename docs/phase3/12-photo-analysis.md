# 12-photo-analysis

🟡 部分完成

设置 MIN_PHOTOS=0 和 REQUIRED_PHOTO_VIEWS 为空允许无图和单图。无图直接从规划进入档案，带图必须通过质量检查与视觉配置。multipart file 配合 view_type=top、hairline、side、other。Pillow 检查 JPEG、PNG、WebP，校正方向、检查像素和亮度、对比度、锐度，生产长边缩至 2048 以内，重编码 JPEG。失败照片必须删除或重选。真实图像理解待验。
