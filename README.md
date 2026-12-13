Hardware-Search is streamlit application running tavily for web searches to locate hardware for DIY and at home projects. A tavily api key (https://www.tavily.com/) is required for use.

## Setup
### Step 1
run the "uv sync" command in the terminal to install the packages.

### Step 2
Create a folder named ".streamlit" in the same location as the main.py file

### Step 3
In the ".streamlit" folder, create a file callted "secrets.toml".

### Step 4
In "secrets.toml" add a line for TAVILY_API_KEY = "your_api_key" and save the file.

#### --------------------------------------------------------------

## Use
### Step 1
Run the command "uv run streamlit main.py" in the terminal

### Step 2
Type a description of the parts you looking for in the search area. Then press the Search button.

### Step 3
From the list of products, use the checkbox to add them to the cart
