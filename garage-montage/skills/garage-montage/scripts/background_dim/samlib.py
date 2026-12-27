import numpy as np, onnxruntime as ort, cv2
D='/root/.rembg/models/sam/sam_vit_b_01ec64.'
so=ort.SessionOptions(); so.intra_op_num_threads=4
ENC=ort.InferenceSession(D+'encoder.onnx',so); DEC=ort.InferenceSession(D+'decoder.onnx',so)
S=1024/1920.
# work in a landscape frame: rotate portrait 90 deg clockwise; (x,y)->(1919-y,x)
def embed(rgb):
    r=cv2.rotate(rgb,cv2.ROTATE_90_CLOCKWISE)
    im=np.zeros((1024,1024,3),np.float32); im[:576]=cv2.resize(r,(1024,576),interpolation=cv2.INTER_AREA)
    return ENC.run(None,{'input_image':im})[0]
def decode(emb,pos,neg,mask_in=None,box=None):
    pts=[[1919-p[1],p[0]] for p in list(pos)+list(neg)]; lab=[1]*len(pos)+[0]*len(neg)
    if box is not None:
        x0,y0,x1,y1=box; pts+= [[1919-y1,x0],[1919-y0,x1]]; lab+=[2,3]
    c=np.array(pts+[[0,0]],np.float32)[None]*S; l=np.array(lab+[-1],np.float32)[None]
    mi=np.zeros((1,1,256,256),np.float32) if mask_in is None else mask_in
    m,iou,low=DEC.run(None,{'image_embeddings':emb,'point_coords':c,'point_labels':l,'mask_input':mi,
        'has_mask_input':np.array([0. if mask_in is None else 1.],np.float32),'orig_im_size':np.array([576,1024],np.float32)})
    logit=cv2.rotate(np.ascontiguousarray(m[0,0]),cv2.ROTATE_90_COUNTERCLOCKWISE)  # 1024x576 portrait
    return logit,iou[0],low
def lowres_to_full(low):
    lo=cv2.resize(low,(1024,1024),interpolation=cv2.INTER_LINEAR)[:576,:1024]
    p=cv2.rotate(np.ascontiguousarray(lo),cv2.ROTATE_90_COUNTERCLOCKWISE)
    return cv2.resize(p,(1080,1920),interpolation=cv2.INTER_LINEAR)
def full_to_lowres(mask):  # mask 1920x1080 float in [0,1] -> 1x1x256x256 logits
    r=cv2.rotate(mask.astype(np.float32),cv2.ROTATE_90_CLOCKWISE)
    r=cv2.resize(r,(1024,576),interpolation=cv2.INTER_AREA)
    pad=np.zeros((1024,1024),np.float32); pad[:576]=r
    lo=cv2.resize(pad,(256,256),interpolation=cv2.INTER_AREA)
    return ((lo*2-1)*8)[None,None].astype(np.float32)
