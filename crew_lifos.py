from crewai import Agent, Task, Crew, Process
from langchain.tools import tool

# ==========================================================
# TOOLS
# ==========================================================

@tool
def read_email(email_text: str) -> str:
    """Reads and returns the email content."""
    return email_text


@tool
def schedule_meeting(title: str, time: str) -> str:
    """Schedules a meeting in calendar."""
    return f"Meeting '{title}' scheduled at {time}"


@tool
def create_task(task_name: str, due_date: str) -> str:
    """Creates a task in Notion."""
    return f"Task '{task_name}' created with deadline {due_date}"


@tool
def generate_reply(summary: str) -> str:
    """Generates an email reply."""
    return f"Reply drafted for email summary: {summary}"


# ==========================================================
# AGENTS
# ==========================================================

email_analyzer = Agent(
    role="Email Intelligence Analyst",
    goal="Analyze incoming emails and identify intent such as meeting requests, tasks, or follow-ups",
    backstory="""
    You are an AI assistant specialized in email triaging.
    You extract key information like urgency, meeting requests,
    deadlines, and action items.
    """,
    tools=[read_email],
    verbose=True
)


scheduler_agent = Agent(
    role="Calendar Manager",
    goal="Schedule meetings and manage calendar conflicts",
    backstory="""
    You manage calendar events. Whenever a meeting request is detected,
    you schedule the event and handle conflicts intelligently.
    """,
    tools=[schedule_meeting],
    verbose=True
)


task_manager = Agent(
    role="Task Management Assistant",
    goal="Convert action items from emails into structured tasks",
    backstory="""
    You ensure every actionable email becomes a task in the productivity
    system like Notion with deadlines and descriptions.
    """,
    tools=[create_task],
    verbose=True
)


reply_agent = Agent(
    role="Email Communication Assistant",
    goal="Draft professional replies for incoming emails",
    backstory="""
    You are responsible for writing professional and polite email
    responses based on the analyzed email context.
    """,
    tools=[generate_reply],
    verbose=True
)

# ==========================================================
# TASKS
# ==========================================================

analyze_email = Task(
    description="""
    Analyze the incoming email and determine:
    - urgency
    - type (meeting_request, task_assignment, follow_up)
    - summary of email
    """,
    expected_output="Structured email analysis with summary and intent.",
    agent=email_analyzer
)


schedule_task = Task(
    description="""
    If the email contains a meeting request, schedule the meeting
    in the calendar with the proposed time.
    """,
    expected_output="Confirmation that the meeting was scheduled.",
    agent=scheduler_agent
)


create_notion_task = Task(
    description="""
    If the email contains an actionable task or deadline,
    create a task entry with due date.
    """,
    expected_output="Task created confirmation.",
    agent=task_manager
)


draft_reply = Task(
    description="""
    Draft a professional reply acknowledging the email and confirming
    any actions taken.
    """,
    expected_output="Email reply draft.",
    agent=reply_agent
)


# ==========================================================
# CREW
# ==========================================================

lifeos_crew = Crew(
    agents=[
        email_analyzer,
        scheduler_agent,
        task_manager,
        reply_agent
    ],
    tasks=[
        analyze_email,
        schedule_task,
        create_notion_task,
        draft_reply
    ],
    process=Process.sequential,
    verbose=True
)

# ==========================================================
# EXECUTION
# ==========================================================

if __name__ == "__main__":

    email_input = """
    Subject: Meeting to discuss Q2 roadmap

    Let's schedule a meeting this Friday at 4 PM to discuss the Q2
    product roadmap before sprint planning.
    """

    result = lifeos_crew.kickoff(inputs={"email_text": email_input})

    print("\n\nFinal Output\n")
    print(result)