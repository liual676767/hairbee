/** 平台能力适配层：登录/支付/分享/拍照/相册等差异统一收敛在此处 */
export interface PickedImage {
  path: string
  size?: number
}

/** 选择或拍摄图片（H5 与微信小程序分别使用各自平台 API） */
export function chooseImages(count = 3, source: 'camera' | 'album' | 'both' = 'both'): Promise<PickedImage[]> {
  return new Promise((resolve, reject) => {
    const sourceType: Array<'camera' | 'album'> = source === 'both' ? ['album', 'camera'] : [source]
    // #ifdef MP-WEIXIN
    ;(uni as any).chooseMedia({
      count,
      mediaType: ['image'],
      sourceType,
      sizeType: ['compressed'],
      success: (res: any) => {
        const files = (res.tempFiles || []).map((file: any) => ({ path: file.tempFilePath, size: file.size }))
        resolve(files)
      },
      fail: (err: any) => reject(err)
    })
    // #endif
    // #ifndef MP-WEIXIN
    uni.chooseImage({
      count,
      sizeType: ['compressed'],
      sourceType,
      success: (res: any) => {
        const paths: string[] = res.tempFilePaths || []
        const files: any[] = res.tempFiles || []
        resolve(paths.map((path, index) => ({ path, size: files[index]?.size })))
      },
      fail: (err: any) => reject(err)
    })
    // #endif
  })
}

export function previewLocalImage(current: string, urls: string[]): void {
  uni.previewImage({ current, urls: urls.length ? urls : [current] })
}

export function isUserCancel(err: any): boolean {
  const msg = String(err?.errMsg || err?.message || '')
  return msg.includes('cancel')
}

export function getPlatformLabel(): string {
  // #ifdef MP-WEIXIN
  return '微信小程序'
  // #endif
  // #ifdef H5
  return 'H5 网页'
  // #endif
  // #ifndef MP-WEIXIN || H5
  return '移动端'
  // #endif
}
