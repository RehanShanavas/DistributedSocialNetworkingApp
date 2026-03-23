from django.contrib.admin.views.decorators import staff_member_required
from django.shortcuts import get_object_or_404, redirect, render

from .forms import RemoteNodeForm
from .models import RemoteNode


@staff_member_required
def node_list(request):
    """
    Display all remote nodes. Staff/admin only.
    """
    nodes = RemoteNode.objects.all().order_by("url")
    return render(request, "nodes/node_list.html", {"nodes": nodes})


@staff_member_required
def node_add(request):
    """
    Add a new remote node connection.
    """
    if request.method == "POST":
        form = RemoteNodeForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect("nodes:node_list")
    else:
        form = RemoteNodeForm()
    return render(request, "nodes/node_form.html", {"form": form, "action": "Add"})


@staff_member_required
def node_edit(request, node_id):
    """
    Edit an existing remote node (change URL, credentials, or enabled status).
    """
    node = get_object_or_404(RemoteNode, id=node_id)
    if request.method == "POST":
        form = RemoteNodeForm(request.POST, instance=node)
        if form.is_valid():
            form.save()
            return redirect("nodes:node_list")
    else:
        form = RemoteNodeForm(instance=node)
    return render(request, "nodes/node_form.html", {"form": form, "action": "Edit", "node": node})


@staff_member_required
def node_delete(request, node_id):
    """
    Delete a remote node connection.
    """
    node = get_object_or_404(RemoteNode, id=node_id)
    if request.method == "POST":
        node.delete()
        return redirect("nodes:node_list")
    return render(request, "nodes/node_confirm_delete.html", {"node": node})


@staff_member_required
def node_toggle(request, node_id):
    """
    Quickly enable or disable a node without opening the full edit form.
    """
    node = get_object_or_404(RemoteNode, id=node_id)
    node.is_enabled = not node.is_enabled
    node.save()
    return redirect("nodes:node_list")