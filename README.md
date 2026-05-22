# dab---data-api-builder
An example of how to start and setup data api builder to support M2M with custom roles


Github projet: https://github.com/Azure/data-api-builder

Start following instrucntion from https://github.com/Azure/data-api-builder

# 1 Install DAB
## 1.1 Install dotnet command line
Download from https://get.dot.net

**NOTE: BEFORE INSTALL**
(After run the command above, it does not work. The version installed was 10.0.8, however DAB needs 8.0.0  
Must be installed this version:   
https://dotnet.microsoft.com/pt-br/download/dotnet/thank-you/runtime-8.0.27-windows-x64-installer?cid=getdotnetcore

Run via command line:
winget install --id Microsoft.DotNet.AspNetCore.8 -e --source winget --accept-package-agreements --accept-source-agreements
)


**Validate your installation**
```
dotnet --version
```

## 1.2. Install the dab command line
The Data API builder (DAB) command line is cross-platform and intended for local developer use.
```
dotnet tool install microsoft.dataapibuilder -g
```

## 1.2.1 Update Nuget
Run it only in case of error
In case you get a Nuget error, run this command  
Error: 
```
PS C:\Users\vmsilva> dotnet tool install microsoft.dataapibuilder -g
No NuGet sources are defined or enabled
```
Run the command

```
dotnet nuget add source https://api.nuget.org/v3/index.json -n nuget.org
```


### 1.3 Validate your installation

```
dab --version
```

# 2 Instantiate a SQL Server Database in Azure

## 2.1 Instantiate SQL Server Instance
Instanciate a Azure SQL Instance
Access to instance:
https://portal.azure.com/#@bi4all.pt/resource/subscriptions/0e4122ad-2b48-482b-a437-60ff3d2fd110/resourceGroups/rg-ai-sql-server-mcp/providers/Microsoft.Sql/servers/bi4all-dev-mcp-sqlserver/databases/bi4all-dev-mcp-sqlserver/overview


## 2.2 Create Table
Following the example from github
```
CREATE TABLE dbo.Todo
(
    Id INT PRIMARY KEY IDENTITY,
    Title NVARCHAR(500) NOT NULL,
    IsCompleted BIT NOT NULL DEFAULT 0
);
INSERT dbo.Todo (Title, IsCompleted)
VALUES
    ('Walk the dog', 0),
    ('Feed the fish', 0),
    ('Clean the cat', 1);
```

# 3 Prepare DAB Configuration files

## 3.1 - Setup connection String
Choose one option, PowerShell or Windows  
Copy the connection String from Azure Portal.  
Connection String Example: 

```
my-connection-string=Server=tcp:bi4all-dev-mcp-sqlserver.database.windows.net,1433;Initial Catalog=bi4all-dev-mcp-sqlserver;Persist Security Info=False;User ID=vmsilva@bi4all.pt;MultipleActiveResultSets=False;Encrypt=True;TrustServerCertificate=False;Authentication=Active Directory Default;
```

```
PowerShell (Windows)
echo "my-connection-string=$env:database_connection_string" > .env
```
```
cmd.exe (Windows)
echo my-connection-string=%database_connection_string% > .env
```

## 3.2 - Create initial config file

dab init --database-type mssql --connection-string "@env('my-connection-string')" --host-mode development

## 3.3 - Add the created table to configuration

```
dab add Todo --source "dbo.Todo" --permissions "anonymous:*"
```

# 4 - Run Data API Builder
```
dab start
```
# 4.1 - In case of Auth Error, in previous command, Authenticate yourself
```
az login --scope https://database.windows.net//.default
```







# 5 - Running the Client


easyauth-roles: It must include all the permissions that the user has
role: Includes the role that we want to apply in the current request


How to run the MCP client:
```
python.exe mcp_client_example.py --list-todos --role backoffice-team --easyauth-user vmsilva@bi4all.pt --easyauth-roles backoffice-team,authenticated --debug-headers

Reuturns OK 


python.exe mcp_client_example.py --list-todos --role authenticated --easyauth-user vmsilva@bi4all.pt --easyauth-roles backoffice-team,authenticated --debug-headers

Reuturns Error: authenticated role does not have access to todo
```