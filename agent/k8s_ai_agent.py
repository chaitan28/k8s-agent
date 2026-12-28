
import boto3
from kubernetes import client, config

# Kubernetes connection
config.load_kube_config()
v1 = client.CoreV1Api()

# Bedrock connection
bedrock = boto3.client(
    "bedrock-runtime",
    region_name="us-east-1"
)

MODEL_ID = "openai.gpt-oss-20b-1:0"


# AI analysis function
def analyze_issue(data):

    prompt = f"""
    You are a Senior Kubernetes DevOps Engineer.

    Analyze the following Kubernetes diagnostic data:

    {data}

    Provide:
    1. Root cause
    2. Explanation
    3. Troubleshooting commands
    4. Recommended solution

    Keep the answer simple and practical.
    Do not execute any changes.
    """

    response = bedrock.converse(
        modelId=MODEL_ID,
        messages=[
            {
                "role": "user",
                "content": [{"text": prompt}]
            }
        ],
        inferenceConfig={
            "maxTokens": 1200,
            "temperature": 0.2
        }
    )

    print("\nAI ANALYSIS\n")

    for block in response["output"]["message"]["content"]:
        if "text" in block:
            print(block["text"])



# Tool 1: Get unhealthy pods
def get_unhealthy_pods():

    pods = v1.list_pod_for_all_namespaces()

    for pod in pods.items:

        namespace = pod.metadata.namespace
        name = pod.metadata.name
        issues = []

        if pod.status.phase == "Pending":
            issues.append("Pending")

        for container in pod.status.container_statuses or []:

            if container.state.waiting:
                issues.append(container.state.waiting.reason)

            if container.state.terminated:
                issues.append(container.state.terminated.reason)

        if issues:
            print("\nNamespace:", namespace)
            print("Pod Name:", name)
            print("Issues:", sorted(set(issues)))


# Tool 2: Get pod logs and events
def troubleshoot_pod():

    name = input("Enter pod name: ")
    namespace = input("Enter namespace (default): ") or "default"

    try:

        pod = v1.read_namespaced_pod(name, namespace)

        try:
            logs = v1.read_namespaced_pod_log(
                name,
                namespace,
                tail_lines=30
            )
        except Exception:
            logs = "Logs unavailable"

        events = v1.list_namespaced_event(namespace)

        event_data = []

        for event in events.items:
            if event.involved_object.name == name:
                event_data.append(
                    event.reason + ": " + event.message
                )

        data = {
            "pod": name,
            "namespace": namespace,
            "status": pod.status.phase,
            "logs": logs,
            "events": event_data[-10:]
        }

        analyze_issue(data)

    except Exception as e:
        print("Error:", e)


# Tool 3: Check node health
def get_node_status():

    nodes = v1.list_node()

    for node in nodes.items:

        print("\nNode:", node.metadata.name)

        for condition in node.status.conditions:

            if condition.type == "Ready":
                print("Ready:", condition.status)

                if condition.status != "True":
                    print("Node is not ready!")


# Tool 4: Analyze namespace events
def get_events():

    namespace = input("Enter namespace (default): ") or "default"

    events = v1.list_namespaced_event(namespace)

    for event in events.items:

        print(
            event.reason,
            "-",
            event.message
        )

# Tool 5: AI Remediation Planner
def remediation_planner(data):

    prompt = f"""
    You are a Senior Kubernetes DevOps Engineer.

    Analyze this Kubernetes issue:
    {data}

    Suggest ONE safe remediation action.

    Return:
    1. Root cause
    2. Recommended action
    3. Reason
    4. Required parameters

    Supported actions:
    - UPDATE_IMAGE
    - RESTART_DEPLOYMENT
    - SCALE_DEPLOYMENT
    - NO_ACTION

    Rules:
    - Do not invent image names.
    - Do not invent deployment names.
    - Do not recommend deleting resources.
    - If the root cause is unclear, return NO_ACTION.
    - Never execute changes.
    """

    response = bedrock.converse(
        modelId=MODEL_ID,
        messages=[
            {
                "role": "user",
                "content": [{"text": prompt}]
            }
        ],
        inferenceConfig={
            "maxTokens": 1000,
            "temperature": 0.1
        }
    )

    print("\nAI REMEDIATION PLAN\n")

    for block in response["output"]["message"]["content"]:
        if "text" in block:
            print(block["text"])


# Tool 6: Kubernetes Remediation Executor
def execute_remediation():

    apps = client.AppsV1Api()

    print("\nKUBERNETES REMEDIATION")
    print("1. Update deployment image")
    print("2. Restart deployment")
    print("3. Scale deployment")
    print("4. Cancel")

    choice = input("\nSelect action: ")

    namespace = input("Enter namespace (default): ") or "default"
    deployment = input("Enter deployment name: ")

    try:

        # Validate deployment
        current = apps.read_namespaced_deployment(
            deployment, namespace
        )

        if choice == "1":

            
            print("\nAvailable containers:")

            for c in current.spec.template.spec.containers:
              print("-", c.name)
              
            container = input("Enter container name: ")
            image = input("Enter new image: ")
            if not any(c.name == container for c in current.spec.template.spec.containers):
                print("Container not found.")
                return

            approval = input(
                f"Update {container} image to {image}? (yes/no): "
            )

            if approval.lower() != "yes":
                print("Cancelled.")
                return

            apps.patch_namespaced_deployment(
                deployment,
                namespace,
                {
                    "spec": {
                        "template": {
                            "spec": {
                                "containers": [{
                                    "name": container,
                                    "image": image
                                }]
                            }
                        }
                    }
                }
            )

        elif choice == "2":

            approval = input(
                f"Restart deployment {deployment}? (yes/no): "
            )

            if approval.lower() != "yes":
                print("Cancelled.")
                return

            apps.patch_namespaced_deployment(
                deployment,
                namespace,
                {
                    "spec": {
                        "template": {
                            "metadata": {
                                "annotations": {
                                    "kubectl.kubernetes.io/restartedAt":
                                        "2026-12-28T00:00:00Z"
                                }
                            }
                        }
                    }
                }
            )

        elif choice == "3":

            replicas = int(input("Enter replica count: "))

            if replicas < 0:
                print("Invalid replica count.")
                return

            approval = input(
                f"Scale {deployment} to {replicas} replicas? (yes/no): "
            )

            if approval.lower() != "yes":
                print("Cancelled.")
                return

            apps.patch_namespaced_deployment(
                deployment,
                namespace,
                {"spec": {"replicas": replicas}}
            )

        else:
            print("Cancelled.")
            return

        print("\nRemediation request submitted.")

        updated = apps.read_namespaced_deployment(
            deployment, namespace
        )

        print("Desired replicas:", updated.spec.replicas)
        print("Ready replicas:", updated.status.ready_replicas or 0)

    except Exception as e:
        print("Remediation error:", e)

# Main menu
while True:

    print("\n========================================")
    print(" KUBERNETES AI TROUBLESHOOTING AGENT")
    print("========================================")

    print("1. Check unhealthy pods")
    print("2. Troubleshoot a specific pod")
    print("3. Check node health")
    print("4. Analyze Kubernetes events")
    print("5. AI Remediation")
    print("6. Exit")

    choice = input("\nEnter your choice: ")

    if choice == "1":
        get_unhealthy_pods()

    elif choice == "2":
        troubleshoot_pod()

    elif choice == "3":
        get_node_status()

    elif choice == "4":
        get_events()

    elif choice == "5":
        execute_remediation()

    elif choice == "6":
        print("Agent stopped.")
        break

    else:
        print("Invalid choice!")

