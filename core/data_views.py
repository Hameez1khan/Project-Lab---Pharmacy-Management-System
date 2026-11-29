import uuid
from django.http import JsonResponse,FileResponse
from django.views.decorators.http import require_POST
from .permissions import admin_required
from .jobs import submit_job,get_job,DIRECTORY

@admin_required
@require_POST
def start_job(request):
    action=request.POST.get("action","")
    uploaded=None
    if action in ("merge_data","desktop_inventory","restore"):
        file=request.FILES.get("file")
        if file is None:return JsonResponse({"error":"file_required"},status=400)
        if file.size>(150 if action=="restore" else 20)*1024*1024:return JsonResponse({"error":"file_too_large"},status=400)
        if action=="restore" and not request.user.check_password(request.POST.get("password","")):
            return JsonResponse({"error":"invalid_login"},status=403)
        # The server selects the extension by operation. This retains the
        # format signal required by parsers without trusting a client filename.
        uploaded=DIRECTORY/("upload-"+uuid.uuid4().hex+(".sqlite3" if action=="restore" else ".xlsx"))
        with uploaded.open("wb") as handle:
            for chunk in file.chunks():handle.write(chunk)
    try:
        job=submit_job(request.user,action,request.language,uploaded,{key:request.POST.get(key,"") for key in ("start","end","kind")})
    except (ValueError,PermissionError) as exc:
        if uploaded:uploaded.unlink(missing_ok=True)
        return JsonResponse({"error":str(exc)},status=400)
    return JsonResponse({"id":job.id},status=202)

@admin_required
def job_status(request,job_id):
    try:job=get_job(job_id,request.user)
    except PermissionError:return JsonResponse({"error":"forbidden"},status=403)
    return JsonResponse({"status":job.status,"result":job.result,"error":job.error,"download":f"/data/jobs/{job.id}/download/" if job.status=="completed" and job.output else None})

@admin_required
def job_download(request,job_id):
    try:job=get_job(job_id,request.user)
    except PermissionError:return JsonResponse({"error":"forbidden"},status=403)
    if job.status!="completed" or not job.output or not job.output.exists():return JsonResponse({"error":"file_required"},status=404)
    return FileResponse(job.output.open("rb"),as_attachment=True,filename="KhalisDawa-"+job.action+job.output.suffix)
