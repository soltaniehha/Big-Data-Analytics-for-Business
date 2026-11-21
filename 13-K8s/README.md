# Lecture 13: Generative AI and Kubernetes

| File | What it covers | Runs on |
|---|---|---|
| `01-Chat-Completion.ipynb` | OpenAI's Responses API: instructions, reasoning effort, streaming, chat history, structured outputs, web search, a Gradio chatbot | Colab, with an OpenAI API key saved as the secret `OpenAI_API_Key` |
| `02-Run-an-LLM-Locally.ipynb` | Running Llama 3.2 yourself with `transformers`, checking its answers against pandas, a streaming chatbot, and how the notebook maps onto Kubernetes | Colab with a T4 GPU, and a Hugging Face token saved as the secret `HF_TOKEN` |
| `docker/` | The notebook's analysis as a container that runs as a Kubernetes Job on GKE | Cloud Shell (steps below) |

Kubernetes app originally built by Barrett Ratzlaff (MSBA 2026).

---

## Run the Flight Analysis on Kubernetes (GKE)

The job loads `Llama-3.2-1B-Instruct` on a CPU node, computes a few facts about the 2015 flight data with pandas, and prints a short briefing written by the model.

**Before you start**
- A Google Cloud project with billing turned on.
- A Hugging Face token, and access approved for [Llama-3.2-1B-Instruct](https://huggingface.co/meta-llama/Llama-3.2-1B-Instruct) (see notebook 02).
- About an hour. The cluster costs money while it exists, so do the **Cleanup** section at the end.

Run everything below in **Cloud Shell**.

### 1. Set your project and get the files
```bash
gcloud config set project YOUR_PROJECT_ID
export PROJECT_ID=$(gcloud config get-value project)
export REGION=us-central1
export ZONE=us-central1-b

git clone https://github.com/soltaniehha/Big-Data-Analytics-for-Business.git
cd Big-Data-Analytics-for-Business/13-K8s/docker
```

### 2. Turn on the APIs
```bash
gcloud services enable container.googleapis.com artifactregistry.googleapis.com
```

### 3. Create a repository for the image
Artifact Registry stores container images, the same way a bucket stores files.
```bash
gcloud artifacts repositories create llm-app-repo \
    --repository-format=docker --location=$REGION --description="LLM container images"

gcloud auth configure-docker $REGION-docker.pkg.dev
```

### 4. Build and push the image
```bash
export IMAGE=$REGION-docker.pkg.dev/$PROJECT_ID/llm-app-repo/flight-analysis-local:v1

docker build -t $IMAGE .
docker push $IMAGE
```
The image is about 2 GB, so the build and push take a few minutes. The model weights are not in the image. The job downloads them each time it starts.

### 5. Create the cluster
A single 4 vCPU, 16 GB machine is enough for the 1B model.
```bash
gcloud container clusters create flight-llm-cluster \
    --zone=$ZONE --machine-type=e2-standard-4 --num-nodes=1

gcloud container clusters get-credentials flight-llm-cluster --zone=$ZONE
```
The second command points `kubectl` at the new cluster. Creating the cluster takes about five minutes.

### 6. Store the Hugging Face token as a Secret
The job reads the token from this Secret, so it never appears in the image or in `job.yaml`.
```bash
kubectl create secret generic huggingface-token --from-literal=token='hf_YOUR_TOKEN'
```

### 7. Run the job
Put your project id into `job.yaml`, then submit it:
```bash
sed -i "s/PROJECT_ID/$PROJECT_ID/" job.yaml
kubectl apply -f job.yaml
```

### 8. Watch it
```bash
kubectl get jobs,pods                 # STATUS goes ContainerCreating -> Running -> Completed
kubectl logs -f job/flight-analysis-local-llm
```
`logs -f` follows the output as it is written. Downloading the model and generating on CPU takes a few minutes.

### Run it again with different settings
A Job runs once. To change the model or token limit, edit the `env` values in `job.yaml` (no rebuild needed), then replace the job:
```bash
kubectl delete job flight-analysis-local-llm
kubectl apply -f job.yaml
```
If you change `app.py`, rebuild and push with a new tag (`:v2`) and update `image:` in `job.yaml`.

### If something goes wrong
| You see | Likely cause |
|---|---|
| `ImagePullBackOff` | The image path in `job.yaml` is wrong, or the nodes can't read Artifact Registry. For the second case, run `gcloud projects add-iam-policy-binding $PROJECT_ID --member="serviceAccount:$(gcloud projects describe $PROJECT_ID --format='value(projectNumber)')-compute@developer.gserviceaccount.com" --role=roles/artifactregistry.reader` |
| `CreateContainerConfigError` | The `huggingface-token` Secret is missing (step 6) |
| `401` or `GatedRepoError` in the logs | The token is wrong, or Meta hasn't approved your access to the model yet |
| `OOMKilled` | The model needs more memory than the limit in `job.yaml`. The 3B model does not fit on this node |
| `Pending` for a long time | Run `kubectl describe pod -l app=flight-analysis-local-llm` and read the Events at the bottom |

---

## Cleanup (Prevent Ongoing Costs)

```bash
# 1. The cluster: by far the largest cost. Deleting it also removes the job and the Secret.
gcloud container clusters delete flight-llm-cluster --zone=$ZONE

# 2. The image repository (storage charges)
gcloud artifacts repositories delete llm-app-repo --location=$REGION
```
Check in the console under **Kubernetes Engine** and **Artifact Registry** that nothing is left.
