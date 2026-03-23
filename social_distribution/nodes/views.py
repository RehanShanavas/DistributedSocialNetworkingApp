from django.contrib.admin.views.decorators import staff_member_required
from django.shortcuts import get_object_or_404, redirect, render

from .forms import InboxCredentialForm, RemoteNodeForm
from .models import InboxCredential, RemoteNode


# ---------------------------------------------------------------------------
# Main node management page
# ---------------------------------------------------------------------------

@staff_member_required
def node_list(request):
    """
    Show all outgoing node connections and all inbox credentials on one page.
    Staff only.
    """
    nodes = RemoteNode.objects.all().order_by("url")
    credentials = InboxCredential.objects.all().order_by("label")
    return render(request, "nodes/node_list.html", {
        "nodes": nodes,
        "credentials": credentials,
    })


# ---------------------------------------------------------------------------
# Outgoing node (RemoteNode) CRUD
# ---------------------------------------------------------------------------

@staff_member_required
def node_add(request):
    """Add a new outgoing remote node connection."""
    if request.method == "POST":
        form = RemoteNodeForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect("nodes:node_list")
    else:
        form = RemoteNodeForm()
    return render(request, "nodes/node_form.html", {
        "form": form,
        "action": "Add",
        "section": "outgoing",
    })


@staff_member_required
def node_edit(request, node_id):
    """Edit an existing outgoing remote node."""
    node = get_object_or_404(RemoteNode, id=node_id)
    if request.method == "POST":
        form = RemoteNodeForm(request.POST, instance=node)
        if form.is_valid():
            form.save()
            return redirect("nodes:node_list")
    else:
        form = RemoteNodeForm(instance=node)
    return render(request, "nodes/node_form.html", {
        "form": form,
        "action": "Edit",
        "section": "outgoing",
        "node": node,
    })


@staff_member_required
def node_delete(request, node_id):
    """Delete an outgoing remote node connection."""
    node = get_object_or_404(RemoteNode, id=node_id)
    if request.method == "POST":
        node.delete()
        return redirect("nodes:node_list")
    return render(request, "nodes/node_confirm_delete.html", {
        "obj": node,
        "obj_type": "outgoing node",
        "obj_label": node.url,
        "toggle_url": "nodes:node_toggle",
    })


@staff_member_required
def node_toggle(request, node_id):
    """Toggle enabled/disabled on an outgoing node."""
    node = get_object_or_404(RemoteNode, id=node_id)
    node.is_enabled = not node.is_enabled
    node.save()
    return redirect("nodes:node_list")


# ---------------------------------------------------------------------------
# Incoming credentials (InboxCredential) CRUD
# ---------------------------------------------------------------------------

@staff_member_required
def credential_add(request):
    """Add a new inbox credential (what a remote node uses to call your inbox)."""
    if request.method == "POST":
        form = InboxCredentialForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect("nodes:node_list")
    else:
        form = InboxCredentialForm()
    return render(request, "nodes/node_form.html", {
        "form": form,
        "action": "Add",
        "section": "incoming",
    })


@staff_member_required
def credential_edit(request, cred_id):
    """Edit an existing inbox credential."""
    cred = get_object_or_404(InboxCredential, id=cred_id)
    if request.method == "POST":
        form = InboxCredentialForm(request.POST, instance=cred)
        if form.is_valid():
            form.save()
            return redirect("nodes:node_list")
    else:
        form = InboxCredentialForm(instance=cred)
    return render(request, "nodes/node_form.html", {
        "form": form,
        "action": "Edit",
        "section": "incoming",
        "node": cred,
    })


@staff_member_required
def credential_delete(request, cred_id):
    """Delete an inbox credential."""
    cred = get_object_or_404(InboxCredential, id=cred_id)
    if request.method == "POST":
        cred.delete()
        return redirect("nodes:node_list")
    return render(request, "nodes/node_confirm_delete.html", {
        "obj": cred,
        "obj_type": "inbox credential",
        "obj_label": f"{cred.label} ({cred.username})",
        "toggle_url": "nodes:credential_toggle",
    })


@staff_member_required
def credential_toggle(request, cred_id):
    """Toggle enabled/disabled on an inbox credential."""
    cred = get_object_or_404(InboxCredential, id=cred_id)
    cred.is_enabled = not cred.is_enabled
    cred.save()
    return redirect("nodes:node_list")